from .models import Note

def unread_notes_count(request):
    """Context processor لإضافة عدد الملاحظات غير المقروءة لجميع القوالب"""
    if request.user.is_authenticated:
        count = Note.objects.filter(
            recipient=request.user,
            is_read=False
        ).count()
        return {'unread_notes_count': count}
    return {'unread_notes_count': 0}