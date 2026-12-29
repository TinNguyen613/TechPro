from django import template
from django.templatetags.static import static
from django.utils.html import format_html

from catalog.cloudinary import delivery_url

register = template.Library()


@register.simple_tag
def photo_src(path):
    """`src` of a site photo: from the cloud when connected, else from this machine.

    The local copy takes over when the cloud cannot be reached, so a demo
    without internet still shows every photo.
    """
    local, cloud = static(path), delivery_url(path)
    if not cloud:
        return format_html('src="{}"', local)
    return format_html(
        'src="{}" data-local="{}" onerror="this.onerror=null;this.src=this.dataset.local"',
        cloud,
        local,
    )
