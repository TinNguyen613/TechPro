from .selectors import root_categories


def navigation(request):
    return {"nav_categories": root_categories()}
