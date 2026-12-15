import asyncio
import json
import tempfile
import unittest
import httpx
from careertwin.config import Settings
from careertwin.db import Store
from careertwin.provider import DeepSeekProvider,ProviderError


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.store=Store(self.temp.name)
        self.settings=Settings(provider='deepseek',api_key='not-a-real-key',model='configured-test-model')

    def provider(self,handler):
        return DeepSeekProvider(self.store,self.settings,transport=httpx.MockTransport(handler))

    def test_json_request_is_separate_from_tools(self):
        def handler(request):
            payload=json.loads(request.content)
            self.assertEqual(payload['response_format'],{'type':'json_object'})
            self.assertNotIn('tools',payload)
            return httpx.Response(200,json={'choices':[{'message':{'role':'assistant','content':'{"ok":true}'},'finish_reason':'stop'}]})
        provider=self.provider(handler)
        self.assertTrue(asyncio.run(provider.json_output('JSON test',{}))['ok'])
        with self.assertRaises(ValueError): asyncio.run(provider.complete([],tools=[{}],json_mode=True))

    def test_model_http_error_and_bad_json(self):
        provider=self.provider(lambda request:httpx.Response(503,text='sensitive upstream body'))
        with self.assertRaises(ProviderError) as result: asyncio.run(provider.complete([]))
        self.assertNotIn('sensitive',str(result.exception))
        provider=self.provider(lambda request:httpx.Response(200,json={'choices':[{'message':{'content':'not JSON'}}]}))
        with self.assertRaises(ProviderError): asyncio.run(provider.json_output('JSON test',{}))

    def test_timeout(self):
        def handler(request): raise httpx.ReadTimeout('internal host details')
        with self.assertRaises(ProviderError): asyncio.run(self.provider(handler).complete([]))
