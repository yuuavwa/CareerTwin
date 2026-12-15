import json
import logging
from urllib.parse import urlparse
from .security import reserve_budget, settle_budget


logger = logging.getLogger(__name__)


class ProviderError(RuntimeError): pass


class OutputTruncatedError(ProviderError): pass


class DeepSeekProvider:
    def __init__(self, store, settings, transport=None):
        self.store=store;self.settings=settings;self.transport=transport
        url=urlparse(settings.base_url)
        if url.scheme!='https' or url.username or url.password or url.query or url.fragment:
            raise ValueError('模型 base URL 必须是无凭据的 HTTPS 地址')

    async def complete(self, messages, *, tools=None, json_mode=False, max_tokens=None):
        import httpx
        if tools and json_mode: raise ValueError('JSON 模式与工具调用必须分开')
        limit=max_tokens if max_tokens is not None else self.settings.json_max_tokens if json_mode else self.settings.max_tokens
        if type(limit) is not int or not 100<=limit<=8000:raise ValueError('Invalid output limit')
        payload={'model':self.settings.model,'messages':messages,'max_tokens':limit,'stream':False}
        if tools: payload['tools']=tools
        if json_mode:
            payload['response_format']={'type':'json_object'}
            payload['thinking']={'type':self.settings.json_thinking}
        # Conservative per-call reservation includes all context and maximum completion.
        reserved=len(json.dumps(payload,ensure_ascii=False))+limit
        day=reserve_budget(self.store,self.settings,reserved)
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
                if data['choices'][0].get('finish_reason')=='length':
                    logger.warning('model_request_failed category=output_truncated json_mode=%s max_tokens=%s',json_mode,limit)
                    raise OutputTruncatedError('模型输出被截断，请缩小问题')
                settle_budget(self.store,day,reserved,data.get('usage'))
                return message
        except ProviderError: raise
        except httpx.TimeoutException as exc:
            logger.warning('model_request_failed category=timeout')
            raise ProviderError('模型请求超时，请稍后重试或缩小问题范围') from exc
        except httpx.HTTPStatusError as exc:
            status=exc.response.status_code
            logger.warning('model_request_failed category=http status=%s', status)
            messages={401:'模型认证失败，请管理员检查 API Key',
                      402:'模型账户余额不足，请管理员检查余额',
                      403:'模型访问被拒绝，请管理员检查模型权限',
                      429:'模型服务限流，请稍后重试'}
            message=messages.get(status, '模型服务暂时不可用，请稍后重试' if status>=500
                                 else '模型请求参数不兼容，请管理员检查模型配置')
            raise ProviderError(message) from exc
        except httpx.HTTPError as exc:
            logger.warning('model_request_failed category=connection')
            raise ProviderError('无法连接模型服务，请稍后重试或检查网络') from exc
        except (KeyError,ValueError,TypeError,IndexError) as exc:
            # Never log upstream bodies, credentials, URLs or user/model text.
            logger.warning('model_request_failed category=response_format')
            raise ProviderError('模型响应格式不兼容，请管理员检查模型配置') from exc

    async def json_output(self, system, content):
        messages=[{'role':'system','content':system+' 只输出要求的紧凑 JSON，不输出解释或代码围栏。'},
                  {'role':'user','content':json.dumps(content,ensure_ascii=False)}]
        limit=self.settings.json_max_tokens
        try:
            message=await self.complete(messages,json_mode=True,max_tokens=limit)
        except OutputTruncatedError:
            if limit>=8000:raise ProviderError('结构化输出超出限制，请将 JD 分成更短的条目后重试')
            # Only a confirmed length cutoff gets one bounded retry. Never parse
            # partial JSON, retry network/auth errors, or fall back to fake scores.
            try:
                message=await self.complete(messages,json_mode=True,max_tokens=min(8000,limit*2))
            except OutputTruncatedError as exc:
                raise ProviderError('结构化输出仍超出限制，请将 JD 分成更短的条目后重试') from exc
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
