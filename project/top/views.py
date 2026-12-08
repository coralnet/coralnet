from django.conf import settings
from django.contrib.auth.decorators import permission_required
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse

from annotations.utils import cacheable_annotation_count
from images.utils import cacheable_image_count
from map.utils import cacheable_map_sources
from sources.models import Source
from .utils import get_carousel_images


def index(request):
    """
    This view renders the front page.
    """
    if request.user.is_authenticated:
        return HttpResponseRedirect(reverse('source_list'))

    map_sources = cacheable_map_sources.get()
    carousel_images = get_carousel_images()

    # Gather some stats
    total_sources = Source.objects.all().count()
    total_images = cacheable_image_count.get()
    total_annotations = cacheable_annotation_count.get()

    return render(request, 'top/index.html', {
        'map_sources': map_sources,
        'total_sources': total_sources,
        'total_images': total_images,
        'total_annotations': total_annotations,
        'carousel_images': carousel_images,
    })


@permission_required('is_superuser')
def admin_tools(request):
    """
    Admin tools portal page.
    """
    return render(request, 'top/admin_tools.html', {
        'debug': settings.DEBUG,
    })
