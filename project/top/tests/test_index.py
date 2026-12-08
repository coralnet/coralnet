from unittest import mock

from django.core import mail
from django.test.utils import override_settings
from django.urls import reverse

from lib.tests.utils import BasePermissionTest, CnStandardTest
from sources.models import Source


class PermissionTest(BasePermissionTest):

    def test_index(self):
        url = reverse('index')

        # Index redirects if you're logged in.
        self.assertPermissionGranted(url, None, template='top/index.html')
        self.assertPermissionGranted(
            url, self.user_outsider, template='sources/source_about.html')
        self.assertPermissionGranted(
            url, self.superuser, template='sources/source_list.html')


class IndexCountsTest(CnStandardTest):
    """
    Test the site index page's sitewide counts.
    """
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()

        cls.user = cls.create_user()
        cls.source = cls.create_source(
            cls.user,
            default_point_generation_method=dict(type='simple', points=5))
        cls.labels = cls.create_labels(cls.user, ['A', 'B'], 'GroupA')
        cls.create_labelset(cls.user, cls.source, cls.labels)

    def test_sitewide_counts(self):

        # Upload 4 images.
        images = []
        for _ in range(4):
            images.append(self.upload_image(self.user, self.source))
        # Annotate 3 of them.
        self.add_annotations(self.user, images[0])
        self.add_annotations(self.user, images[1])
        self.add_annotations(self.user, images[2])
        # Create a 2nd source.
        self.create_source(self.user)

        response = self.client.get(reverse('index'))
        self.assertContains(response, "Number of sources: 2")
        self.assertContains(response, "Number of images: 4")
        self.assertContains(response, "Number of point annotations: 15")

    def test_sitewide_count_caching(self):

        with (
            mock.patch(
                'top.views.cacheable_image_count.compute_function',
                return_value=10,
            ) as image_count_mock_obj,
            mock.patch(
                'top.views.cacheable_annotation_count.compute_function',
                return_value=100,
            ) as annotation_count_mock_obj,
        ):
            self.client.get(reverse('index'))
            # Called once
            self.assertEqual(image_count_mock_obj.call_count, 1)
            self.assertEqual(annotation_count_mock_obj.call_count, 1)

            self.client.get(reverse('index'))
            # Not called again
            self.assertEqual(image_count_mock_obj.call_count, 1)
            self.assertEqual(annotation_count_mock_obj.call_count, 1)


class IndexCarouselTest(CnStandardTest):
    """
    Test the site index page's image carousel.
    """
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()

        cls.user = cls.create_user()
        cls.source1 = cls.create_source(cls.user)
        cls.source2 = cls.create_source(cls.user)

        # Upload 5*2 = 10 images.
        for _ in range(5):
            cls.upload_image(cls.user, cls.source1)
            cls.upload_image(cls.user, cls.source2)
        cls.image_ids = (
            list(cls.source1.image_set.values_list('pk', flat=True))
            + list(cls.source2.image_set.values_list('pk', flat=True))
        )

    def test_count_basic(self):
        with self.settings(
            CAROUSEL_IMAGE_COUNT=3, CAROUSEL_IMAGE_POOL=self.image_ids,
        ):
            response = self.client.get(reverse('index'))

        self.assertEqual(
            len(list(response.context['carousel_images'])),
            3,
            msg="Carousel image count should be correct",
        )

    def test_only_images_from_pool(self):
        pool_ids = self.image_ids[:6]
        with self.settings(
            CAROUSEL_IMAGE_COUNT=5, CAROUSEL_IMAGE_POOL=pool_ids,
        ):
            response = self.client.get(reverse('index'))

        carousel_id_set = set(
            image.pk for image in response.context['carousel_images'])

        self.assertTrue(
            carousel_id_set.issubset(set(pool_ids)),
            msg=f"Carousel"
                f" ({','.join([str(pk) for pk in carousel_id_set])})"
                f" should only have images from the pool"
                f" ({','.join([str(pk) for pk in set(pool_ids)])})",
        )

    def test_eligible_less_than_count(self):
        with self.settings(
            CAROUSEL_IMAGE_COUNT=3, CAROUSEL_IMAGE_POOL=self.image_ids[:2],
        ):
            response = self.client.get(reverse('index'))

        self.assertSetEqual(
            set(image.pk for image in response.context['carousel_images']),
            set(self.image_ids[:2]),
            msg="Carousel contents should be the whole pool,"
                " and not having the preferred count"
                " shouldn't result in an error",
        )

    @override_settings(ADMINS=[('Admin', 'admin@example.com')])
    def test_deleted_and_privated(self):
        # Private the 5 images from source1.
        self.source1.visibility = Source.VisibilityTypes.PRIVATE
        self.source1.save()
        # Delete 2 images from source2.
        s2_images = list(self.source2.image_set.all())
        ids_for_deletion = [s2_images[0].pk, s2_images[1].pk]
        s2_images[0].delete()
        s2_images[1].delete()
        remaining_ids = [image.pk for image in s2_images[2:]]

        with self.settings(
            CAROUSEL_IMAGE_COUNT=3, CAROUSEL_IMAGE_POOL=self.image_ids,
        ):
            response = self.client.get(reverse('index'))

        self.assertSetEqual(
            set(image.pk for image in response.context['carousel_images']),
            set(remaining_ids),
            msg="Carousel contents should include only the images that"
                " weren't deleted or privated",
        )

        admin_email = mail.outbox[-1]
        self.assertListEqual(
            admin_email.to,
            ['admin@example.com'],
            msg="Email should be addressed to admin(s)",
        )
        self.assertEqual(
            "[CoralNet] Front-page carousel image needs replacement",
            admin_email.subject,
            msg="Email subject should be correct",
        )

        expected_body_start = (
            "The following image ID(s) are now either deleted"
            " or in private sources: "
        )
        self.assertTrue(
            admin_email.body.startswith(expected_body_start),
            msg="Email body should have the expected start",
        )
        body_remainder = admin_email.body[len(expected_body_start):]
        body_id_set = set(int(token) for token in body_remainder.split(','))
        expected_id_set = set(
            [image.pk for image in self.source1.image_set.all()]
            + ids_for_deletion
        )
        self.assertSetEqual(
            body_id_set,
            expected_id_set,
            msg="Email body should have the expected image IDs",
        )

    def test_zero(self):
        with self.settings(
            CAROUSEL_IMAGE_COUNT=0, CAROUSEL_IMAGE_POOL=[],
        ):
            response = self.client.get(reverse('index'))

        self.assertEqual(
            len(list(response.context['carousel_images'])),
            0,
            msg="Empty carousel shouldn't result in an error",
        )

    def test_cache(self):
        with self.settings(
            CAROUSEL_IMAGE_COUNT=5, CAROUSEL_IMAGE_POOL=self.image_ids,
        ):
            response_1 = self.client.get(reverse('index'))
            response_2 = self.client.get(reverse('index'))

        self.assertListEqual(
            list(response_1.context['carousel_images']),
            list(response_2.context['carousel_images']),
            msg="The second page load should have the same images cached"
                " from the first load",
        )
