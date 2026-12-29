from .selectors import root_categories
from .views import FAVORITES_KEY


def navigation(request):
    return {
        "nav_categories": root_categories(),
        "favorite_ids": request.session.get(FAVORITES_KEY, []),
    }
