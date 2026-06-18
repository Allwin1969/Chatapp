from django.db import models


class Message(models.Model):
    username = models.CharField(max_length=100)
    message = models.TextField()

    reply_to = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='replies'
    )

    is_deleted = models.BooleanField(default=False)
    is_edited = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True)
    edited_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.username}: {self.message[:20]}"
