from django.shortcuts import render


def chat_page(request, username):

    return render(
        request,
        'chat.html',
        {
            'username': username
        }
    )