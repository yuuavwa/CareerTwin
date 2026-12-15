import json
from urllib.parse import urlparse
from .security import reserve_budget


class ProviderError(RuntimeError): pass


class DeepSeekProvider:
    def __init__(self, store, settings, transport=None):
        self.store=store;self.settings=settings;self.transport=transport
        url=urlparse(settings.base_url)
        if url.scheme!='https' or url.username or url.password or url.query or url.fragment:
            raise ValueError('模型 base URL 必须是无凭据的 HTTPS 地址')

    async def complete(self, messages, *, tools=None, json_mode=False):
        import httpx
        if tools and json_mode: raise ValueError('JSON 模式与工具调用必须分开')
        payload={'model':self.settings.model,'messages':messages,'max_tokens':self.settings.max_tokens,'stream':False}
        if tools: payload['tools']=tools
        if json_mode: payload['response_format']={'type':'json_object'}
        # Conservative per-call reservation includes all context and maximum completion.
        reserve_budget(self.store,self.settings,len(json.dumps(payload,ensure_ascii=False))+self.settings.max_tokens)
        try:
            async with httpx.AsyncClient(timeout=self.settings.timeout,follow_redirects=False,trust_env=False,transport=self.transport) as client:
                async with client.stream('POST',self.settings.base_url.rstrip('/')+'/chat/completions',
                                         headers={'Authorization':'Bearer '+self.settings.api_key},json=payload) as response:
                    response.raise_for_status()
                    raw=bytearray()
                    async for chunk in response.aiter_bytes():
                        raw.extend(chunk)
                        if len(raw)>256000: raise ProviderError('模型返回过大')
                data=json.loads(raw)
                message=data['choices'][0]['message']
                if not isinstance(message,dict): raise ValueError('bad message')
                if data['choices'][0].get('finish_reason')=='length': raise ProviderError('模型输出被截断，请缩小问题')
                return message
        except ProviderError: raise
        except (httpx.HTTPError,KeyError,ValueError,TypeError,IndexError) as exc:
            # Do not leak response bodies, keys, private prompts or URLs into public errors.
            raise ProviderError('模型服务调用失败或响应格式不兼容，请稍后重试') from exc

    async def json_output(self, system, content):
        message=await self.complete([{'role':'system','content':system+' 必须输出 JSON。'},{'role':'user','content':json.dumps(content,ensure_ascii=False)}],json_mode=True)
        try:
            result=json.loads(message.get('content',''))
            if not isinstance(result,dict): raise ValueError()
            return result
        except (ValueError,TypeError) as exc: raise ProviderError('模型未返回有效 JSON 对象') from exc

    async def probe(self):
        structured=await self.json_output('返回 JSON {"ok":true}', 'compatibility check')
        message=await self.complete([{'role':'user','content':'Call ping with no arguments.'}],tools=[{'type':'function','function':{'name':'ping','description':'Compatibility probe','parameters':{'type':'object','properties':{}}}}])
        compatible=bool(message.get('tool_calls')) and structured.get('ok') is True
        if not compatible: raise ProviderError('当前模型未通过 JSON / Function Calling 兼容性检查')
        return {'json_output':True,'tool_calls':True,'model':self.settings.model}
