from django.utils.functional import SimpleLazyObject

from .selectors import count_items
from .views import SESSION_KEY


def cart(request):
    return {"cart_count": SimpleLazyObject(lambda: count_items(request.session.get(SESSION_KEY)))}
