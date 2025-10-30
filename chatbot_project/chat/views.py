from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
import json
from .models import Conversation, Message
from .core.chatbot import ChatBotManager

def home_redirect(request):
    """首页重定向到聊天页面"""
    return redirect('chat:chat_home')

@login_required
def chat_home(request):
    """聊天主页"""
    conversations_qs = Conversation.objects.filter(user=request.user).order_by('-created_at')[:10]
    # 仅传递前端需要的字段，避免 QuerySet 序列化错误
    conversations = [
        {
            'id': c.id,
            'title': c.title or f"对话 #{c.id}"
        }
        for c in conversations_qs
    ]
    return render(request, 'chat/chat.html', {
        'conversations': conversations
    })

@csrf_exempt
@login_required
def send_message(request):
    """处理用户消息（AJAX接口）"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            user_message = data.get('message', '').strip()
            
            if not user_message:
                return JsonResponse({'error': '消息不能为空'}, status=400)
            
            # 获取或创建对话
            conversation_id = data.get('conversation_id')
            if conversation_id:
                conversation = Conversation.objects.get(id=conversation_id, user=request.user)
            else:
                # 新对话，使用第一条消息作为标题
                title = user_message[:30] + "..." if len(user_message) > 30 else user_message
                conversation = Conversation.objects.create(
                    user=request.user,
                    title=title
                )
            
            # 保存用户消息
            Message.objects.create(
                conversation=conversation,
                role='user',
                content=user_message
            )
            
            # 获取AI回复
            chatbot = ChatBotManager()
            response = chatbot.get_response(user_message)
            
            if response['success']:
                # 保存AI回复
                Message.objects.create(
                    conversation=conversation,
                    role='assistant',
                    content=response['message']
                )
                
                return JsonResponse({
                    'success': True,
                    'conversation_id': conversation.id,
                    'ai_message': response['message']
                })
            else:
                return JsonResponse({'error': response['error']}, status=500)
                
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    
    return JsonResponse({'error': '方法不允许'}, status=405)

@login_required
def get_conversation(request, conversation_id):
    """获取特定对话的消息"""
    try:
        conversation = Conversation.objects.get(id=conversation_id, user=request.user)
        messages = conversation.messages.all().order_by('timestamp')
        
        messages_data = []
        for msg in messages:
            messages_data.append({
                'id': msg.id,
                'role': msg.role,
                'content': msg.content,
                'timestamp': msg.timestamp.strftime('%H:%M')
            })
        
        return JsonResponse({
            'success': True,
            'title': conversation.title,
            'messages': messages_data
        })
        
    except Conversation.DoesNotExist:
        return JsonResponse({'error': '对话不存在'}, status=404)