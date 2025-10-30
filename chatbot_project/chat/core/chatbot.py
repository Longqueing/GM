import os
from django.conf import settings
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

class ChatBotManager:
    """聊天机器人管理器"""
    
    def __init__(self):
        # 兼容 .env BOM 或不同来源的配置
        env_key = os.getenv('OPENAI_API_KEY')
        settings_key = getattr(settings, 'OPENAI_API_KEY', None)
        self.api_key = (env_key or settings_key or '').strip()
        if not self.api_key:
            raise ValueError("OpenAI API密钥未配置")

        # 模型和可选自定义 Base URL
        model_name = os.getenv('OPENAI_MODEL') or 'qwen/qwen3-14b:free'
        api_base = os.getenv('OPENAI_API_BASE')  # 可为空

        # langchain_openai.ChatOpenAI 参数名为 api_key
        llm_kwargs = {
            'model': model_name,
            'api_key': self.api_key,
            'max_tokens': 1000,
            'temperature': 0.7,
        }
        if api_base:
            llm_kwargs['base_url'] = api_base
        # OpenRouter 等部分网关需要这两个头
        http_referer = os.getenv('OPENAI_HTTP_REFERER') or 'http://localhost'
        app_title = os.getenv('OPENAI_APP_TITLE') or 'Chatbot'
        llm_kwargs['default_headers'] = {
            'HTTP-Referer': http_referer,
            'X-Title': app_title
        }

        self.llm = ChatOpenAI(**llm_kwargs)
        
        self.system_prompt = SystemMessage(
            content="你是一个有用的AI助手，请用中文友好地回答用户的问题。"
        )
    
    def get_response(self, user_message, conversation_history=None):
        """获取AI回复，内置轻量重试与友好报错"""
        import time

        messages = [self.system_prompt]

        if conversation_history:
            for msg in conversation_history:
                role = msg.get('role')
                content = msg.get('content', '')
                if role == 'user':
                    messages.append(HumanMessage(content=content))
                elif role == 'assistant' or role == 'ai':
                    messages.append(AIMessage(content=content))
                else:
                    messages.append(SystemMessage(content=content))

        messages.append(HumanMessage(content=user_message))

        last_err_text = None
        for attempt in range(3):
            try:
                response = self.llm.invoke(messages)
                return {
                    'success': True,
                    'message': response.content,
                    'error': None
                }
            except Exception as e:
                err = str(e)
                last_err_text = err
                # OpenRouter 免费路由常见：429 限流；404 隐私/来源未配置
                rate_limited = ('429' in err) or ('rate limit' in err.lower())
                need_privacy = ('No endpoints found matching your data policy' in err)
                if rate_limited and attempt < 2:
                    time.sleep(1 + attempt)  # 轻量退避
                    continue
                # 不可重试或已用尽
                break

        # 归一化错误文案，便于前端提示
        friendly = last_err_text or '请求失败'
        if '429' in friendly or 'rate limit' in friendly.lower():
            friendly = '免费模型当前限流，请稍后重试，或更换非免费模型/配置有额度的密钥'
        elif 'No endpoints found matching your data policy' in friendly:
            friendly = '免费模型需配置公开来源与隐私策略，请在 OpenRouter 设置中开启并填写 Referer'

        return {
            'success': False,
            'message': None,
            'error': friendly
        }