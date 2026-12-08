import random

from django.conf import settings
from django.core.mail import mail_admins

from images.models import Image
from lib.utils import CacheableValue
from sources.models import Source


def compute_carousel_image_ids():
    """
    Select images for the front page carousel.

    We draw from a pool of images specified in settings.
    """
    pool_existing_images = Image.objects.filter(
        pk__in=settings.CAROUSEL_IMAGE_POOL)
    pool_existing_id_set = set(image.pk for image in pool_existing_images)

    # Deleted images
    ineligible_set = set(settings.CAROUSEL_IMAGE_POOL) - pool_existing_id_set

    # The pool should be hand-picked from public sources. However, sources can
    # always become private later. So we have to watch out to not accidentally
    # show images that should now be private.
    for values in pool_existing_images.values('id', 'source__visibility'):
        if values['source__visibility'] != Source.VisibilityTypes.PUBLIC:
            # Private image
            ineligible_set.add(values['id'])

    eligible_set = set(settings.CAROUSEL_IMAGE_POOL) - ineligible_set

    # Randomly choose a subset from the eligible images.
    if len(eligible_set) >= settings.CAROUSEL_IMAGE_COUNT:
        image_ids = random.sample(
            list(eligible_set), settings.CAROUSEL_IMAGE_COUNT)
    else:
        # Or if there aren't enough eligible images for that, just use all
        # eligible images.
        image_ids = list(eligible_set)

    if ineligible_set:
        ineligible_set_str = ','.join([str(pk) for pk in ineligible_set])
        mail_admins(
            "Front-page carousel image needs replacement",
            f"The following image ID(s) are now either deleted"
            f" or in private sources: {ineligible_set_str}"
        )

    return image_ids


seconds_in_one_day = 60*60*24


cacheable_carousel_image_ids = CacheableValue(
    cache_key='carousel_image_ids',
    # Don't cache this for too long, to stay up to date with which sources
    # are public or not, and to give visitors some variety.
    # But cache this for long enough, so that admins are not notified too
    # frequently about selected images which have been deleted/privated.
    # Updating the image-pool setting requires a server restart, so it may
    # not be doable right away in production.
    cache_timeout_interval=2*seconds_in_one_day,
    compute_function=compute_carousel_image_ids,
)


def get_carousel_images():
    image_ids = cacheable_carousel_image_ids.get()
    return Image.objects.filter(pk__in=image_ids)
