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

    def test_actionable_errors_never_expose_upstream_details(self):
        for status,label in ((401,'认证失败'),(402,'余额不足'),(429,'限流'),(400,'参数不兼容'),(503,'暂时不可用')):
            with self.subTest(status=status):
                provider=self.provider(lambda request:httpx.Response(status,text='SECRET_KEY_AND_PRIVATE_PROMPT'))
                with self.assertLogs('careertwin.provider',level='WARNING') as logs:
                    with self.assertRaises(ProviderError) as caught:
                        asyncio.run(provider.complete([{'role':'user','content':'PRIVATE_PROMPT'}]))
                self.assertIn(label,str(caught.exception))
                self.assertNotIn('SECRET_KEY',str(caught.exception))
                self.assertNotIn('PRIVATE_PROMPT',str(logs.output))
                self.assertIn('status='+str(status),str(logs.output))
        def timeout(request):raise httpx.ReadTimeout('SECRET_URL_AND_KEY')
        with self.assertRaisesRegex(ProviderError,'超时'):
            asyncio.run(self.provider(timeout).complete([]))

    def test_usage_reconciles_only_successful_reservation(self):
        provider=self.provider(lambda request:httpx.Response(200,json={
            'choices':[{'message':{'role':'assistant','content':'OK'},'finish_reason':'stop'}],
            'usage':{'prompt_tokens':10,'completion_tokens':2,'total_tokens':12}}))
        asyncio.run(provider.complete([{'role':'user','content':'hello'}]))
        row=self.store.rows('SELECT * FROM usage')[0]
        self.assertEqual((row['calls'],row['tokens']),(1,12))
        provider=self.provider(lambda request:httpx.Response(503,text='private'))
        with self.assertRaises(ProviderError):asyncio.run(provider.complete([]))
        row=self.store.rows('SELECT * FROM usage')[0]
        self.assertEqual(row['calls'],2)
        self.assertGreater(row['tokens'],12)

    def test_structured_output_has_separate_limit_and_bounded_cutoff_retry(self):
        requests=[]
        def handler(request):
            payload=json.loads(request.content);requests.append(payload)
            self.assertEqual(payload['thinking'],{'type':'disabled'})
            self.assertNotIn('tools',payload)
            if len(requests)==1:
                return httpx.Response(200,json={'choices':[{'message':{'content':'{"unfinished":'},'finish_reason':'length'}]})
            return httpx.Response(200,json={'choices':[{'message':{'content':'{"ok":true}'},'finish_reason':'stop'}]})
        result=asyncio.run(self.provider(handler).json_output('返回 JSON',{}))
        self.assertTrue(result['ok'])
        self.assertEqual([r['max_tokens'] for r in requests],[4096,8000])
        self.assertEqual(self.store.rows('SELECT calls FROM usage')[0]['calls'],2)

    def test_cutoff_is_never_scored_or_retried_without_bound(self):
        calls=[]
        def handler(request):
            calls.append(request)
            return httpx.Response(200,json={'choices':[{'message':{'content':'{"ok":true}'},'finish_reason':'length'}]})
        with self.assertRaisesRegex(ProviderError,'仍超出限制'):
            asyncio.run(self.provider(handler).json_output('返回 JSON',{}))
        self.assertEqual(len(calls),2)
        with self.assertRaisesRegex(ProviderError,'被截断'):
            asyncio.run(self.provider(handler).complete([]))
        self.assertEqual(len(calls),3) # Ordinary chat is never retried.
        chat_payload=json.loads(calls[-1].content)
        self.assertEqual(chat_payload['max_tokens'],1200)
        self.assertNotIn('thinking',chat_payload)

    def test_structured_output_does_not_retry_http_failure(self):
        calls=[]
        def handler(request):
            calls.append(request);return httpx.Response(503,text='private')
        with self.assertRaises(ProviderError):asyncio.run(self.provider(handler).json_output('JSON',{}))
        self.assertEqual(len(calls),1)
