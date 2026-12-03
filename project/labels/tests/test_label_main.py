from pathlib import Path
from unittest import mock
import urllib.parse

from bs4 import BeautifulSoup
from django.test import override_settings
from django.urls import reverse
from django.utils.html import escape as html_escape

from annotations.tests.utils import (
    controlled_sort_hashes, EXPECTED_HASHES)
from calcification.tests.utils import create_global_calcify_table
from jobs.tests.utils import do_job
from lib.tests.utils import (
    BasePermissionTest,
    CnStandardTest,
    IndexesMixin,
    make_media_url_comparable,
)
from lib.tests.utils_html import HtmlAssertionsMixin
from lib.utils import context_scoped_cache
from sources.models import Source
from visualization.utils import get_patch_path
from ..models import LabelGroup, Label
from ..templatetags.labels import (
    popularity_bar as popularity_bar_tag, status_icon as status_icon_tag)
from ..utils import label_popularity


class PermissionTest(BasePermissionTest):

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()

        cls.labels = cls.create_labels(cls.user, ['A', 'B'], 'GroupA')

    def test_label_main(self):
        url = reverse('label_main', args=[self.labels[0].pk])
        template = 'labels/label_main.html'

        self.assertPermissionLevel(url, self.SIGNED_OUT, template=template)

    def test_label_example_patches_ajax(self):
        url = reverse('label_example_patches_ajax', args=[self.labels[0].pk])

        self.assertPermissionLevel(url, self.SIGNED_OUT, is_json=True)


class BaseLabelMainTest(CnStandardTest):

    @classmethod
    def create_source_with_labelset(cls, user, label_names):
        source = cls.create_source(user)
        cls.create_labelset(
            user, source, Label.objects.filter(name__in=label_names))
        return source

    @classmethod
    def upload_image_and_annotate(cls, user, source, annotations):
        image = cls.upload_image(user, source)
        cls.add_annotations(user, image, annotations)
        return image

    @staticmethod
    def update_cache_and_get_result():
        job = do_job('update_label_details')
        return job.result_message

    def get_label_main(self):
        label = Label.objects.get(default_code='A')
        return self.client.get(reverse('label_main', args=[label.pk]))

    def get_example_patches(self, page=1):
        url = reverse(
            'label_example_patches_ajax',
            args=[Label.objects.get(name='A').id])
        params = dict()
        if page != 1:
            params['page'] = page
        self.client.force_login(self.user)
        return self.client.get(url, params).json()

    def get_example_patches_guest(self, page=1):
        url = reverse(
            'label_example_patches_ajax',
            args=[Label.objects.get(name='A').id])
        params = dict()
        if page != 1:
            params['page'] = page
        self.client.logout()
        return self.client.get(url, params).json()

    @staticmethod
    def patch_img_element_count(response):
        """response should be from label_example_patches_ajax."""
        patches_soup = BeautifulSoup(response['patchesHtml'], 'html.parser')
        return len(patches_soup.find_all('img'))


class LabelMainTest(BaseLabelMainTest):
    """
    Test the label detail page.
    """
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()

        cls.user = cls.create_user()

    def test_basic_fields(self):
        group = LabelGroup(name="Group 1", code='G1')
        group.save()
        label = Label(
            name="Label A",
            default_code='A',
            group=group,
            description="This is a\nmultiline description.",
            # This filename will be discarded in favor of a generated one.
            thumbnail=self.sample_image_as_file('_.png'),
            created_by=self.user,
        )
        label.save()

        response = self.get_label_main()
        self.assertStatusOK(response)

        self.assertContains(response, "Name: Label A")

        self.assertContains(response, "Functional Group: Group 1")

        self.assertContains(response, "Default Short Code: A")

        self.assertInHTML(
            "This is a<br>multiline description.",
            response.content.decode())

        self.assertInHTML(
            '<img src="{}" alt="Label A" class="label-thumbnail">'.format(
                label.thumbnail.url),
            response.content.decode())

        # Too lazy to check the date itself, but there should be a line for it.
        self.assertContains(response, "Create Date:")

        self.assertContains(
            response, "Created By: {}".format(self.user.username))

    def test_duplicate(self):
        labels = self.create_labels(self.user, ['A', 'B'], "Group1")

        # Non-duplicate
        response = self.get_label_main()
        self.assertNotContains(response, "THIS LABEL IS A DUPLICATE OF")

        label_a = labels.get(name='A')
        label_b = labels.get(name='B')
        label_b.verified = True
        label_b.save()
        label_a.duplicate = label_b
        label_a.save()

        # Duplicate
        response = self.client.get(reverse('label_main', args=[label_a.pk]))
        self.assertContains(response, "THIS LABEL IS A DUPLICATE OF")
        self.assertInHTML(
            'THIS LABEL IS A DUPLICATE OF: <a href="{}">B</a>'.format(
                reverse('label_main', args=[label_b.pk])
            ),
            response.content.decode())

    def test_verified(self):
        labels = self.create_labels(self.user, ['A'], "Group1")
        label_a = labels.get(name='A')

        response = self.get_label_main()
        self.assertInHTML("Verified: No", response.content.decode())

        label_a.verified = True
        label_a.save()

        response = self.get_label_main()

        status_icon_html = status_icon_tag(label_a)
        verified_html = 'Verified: Yes {}'.format(status_icon_html)
        self.assertInHTML(verified_html, response.content.decode())

    @override_settings(LABEL_DETAIL_SOURCE_SIZE_THRESHOLD=3)
    def test_usage_info(self):
        labels = self.create_labels(self.user, ['A', 'B'], "Group1")
        label_a = labels.get(name='A')

        user_2 = self.create_user()

        user_private_s = self.create_source(
            self.user, visibility=Source.VisibilityTypes.PRIVATE,
            name="User's private source")
        self.create_labelset(self.user, user_private_s, labels)
        img = self.upload_image(self.user, user_private_s)
        # 1 confirmed annotation, and machine annotations which shouldn't
        # contribute to the count
        self.add_robot_annotations(
            self.create_robot(user_private_s), img,
            {1: 'A', 2: 'A', 3: 'A', 4: 'A', 5: 'A'})
        self.add_annotations(self.user, img, {1: 'A'})

        # Public
        # No annotation, but has A in the labelset
        user2_public_s = self.create_source(
            user_2, visibility=Source.VisibilityTypes.PUBLIC,
            name="User 2's public source")
        self.create_labelset(user_2, user2_public_s, labels)

        # Private, 3 or more images
        # A in the labelset
        user2_private_big_s = self.create_source(
            user_2, visibility=Source.VisibilityTypes.PRIVATE,
            name="User 2's bigger private source")
        self.create_labelset(user_2, user2_private_big_s, labels)
        for _ in range(3):
            self.upload_image(user_2, user2_private_big_s)

        # Private, 2 or fewer images
        # A in the labelset
        user2_private_small_s = self.create_source(
            user_2, visibility=Source.VisibilityTypes.PRIVATE,
            name="User 2's smaller private source")
        self.create_labelset(user_2, user2_private_small_s, labels)
        for _ in range(2):
            self.upload_image(user_2, user2_private_small_s)

        # Doesn't have A in the labelset
        user_other_s = self.create_source(
            self.user, name="User's other source")
        self.create_labelset(self.user, user_other_s, labels.filter(name='B'))
        img = self.upload_image(self.user, user_other_s)
        self.add_annotations(self.user, img, {1: 'B'})

        do_job('update_label_details')

        self.client.force_login(self.user)
        response = self.get_label_main()

        # Usage stats.
        # Does include the smaller private source that's not listed.
        self.assertInHTML(
            'Stats: Used in 4 sources and for 1 annotations',
            response.content.decode())

        # Sources using the label.
        # Viewer's private sources first, with strong links.
        # Then other public sources, with links.
        # Then other private sources over LABEL_DETAIL_SOURCE_SIZE_THRESHOLD
        # images, without links.
        self.assertInHTML(
            '<a href="{}"><strong>{}</strong></a> |'
            ' <a href="{}">{}</a> |'
            ' {} |'.format(
                reverse('source_main', args=[user_private_s.pk]),
                html_escape("User's private source"),
                reverse('source_main', args=[user2_public_s.pk]),
                html_escape("User 2's public source"),
                html_escape("User 2's bigger private source"),
            ),
            response.content.decode())

        # Popularity.
        with context_scoped_cache():
            popularity_str = str(int(label_popularity(label_a.pk))) + '%'
            popularity_bar_html = popularity_bar_tag(label_a)
        self.assertInHTML(
            'Popularity: {} {}'.format(
                popularity_str, popularity_bar_html),
            response.content.decode())

    def test_creator_was_deleted(self):
        user2 = self.create_user()

        group = LabelGroup(name="Group 1", code='G1')
        group.save()
        label = Label(
            name="Label A",
            default_code='A',
            group=group,
            description="This is a\nmultiline description.",
            thumbnail=self.sample_image_as_file('_.png'),
            created_by=user2,
        )
        label.save()

        user2.delete()

        response = self.get_label_main()

        # It says Unknown instead of Deleted user, because there is another
        # null-creator case: in the past we have created labels
        # programmatically without assigning a creator.
        self.assertContains(response, "Created By: (Unknown)")

    def test_label_stats_caching(self):
        """
        Load page when cache entry is absent:
        Should show default stats (and not crash).
        Load page after creating cache entry:
        Should show updated stats.
        """
        self.create_labels(self.user, ['A', 'B'], "Group1")

        # A is in 2 sources
        source = self.create_source_with_labelset(self.user, ['A', 'B'])
        source_2 = self.create_source_with_labelset(self.user, ['A', 'B'])
        self.create_source_with_labelset(self.user, ['B'])

        # A is in 3 annotations
        self.upload_image_and_annotate(
            self.user, source, {1: 'A'})
        self.upload_image_and_annotate(
            self.user, source_2, {1: 'A', 2: 'A', 3: 'B'})

        response = self.get_label_main()
        response_soup = BeautifulSoup(response.content, 'html.parser')

        # Should show default stats. Source count here doesn't
        # rely on cache, but other stats do.
        basic_info_soup = response_soup.find(
            'div', class_='label-basic-info')
        self.assertInHTML(
            "Stats: Used in 2 sources and for 0 annotations",
            str(basic_info_soup))
        # assertInHTML() doesn't work here for unknown reasons.
        self.assertIn(
            "Popularity:\n  0%",
            str(basic_info_soup))

        # Create cache entry and load the page again.
        result_message = self.update_cache_and_get_result()
        self.assertEqual(result_message, "Updated details for all 2 label(s)")
        response = self.get_label_main()
        response_soup = BeautifulSoup(response.content, 'html.parser')

        # Should show updated stats. Source count here doesn't
        # rely on cache, but other stats do.
        basic_info_soup = response_soup.find(
            'div', class_='label-basic-info')
        self.assertInHTML(
            "Stats: Used in 2 sources and for 3 annotations",
            str(basic_info_soup))
        # assertInHTML() doesn't work here for unknown reasons.
        self.assertIn(
            "Popularity:\n  17%",
            str(basic_info_soup))

    def test_big_enough_sources_caching(self):
        """
        Test caching of the info saying how many images each source has.
        That shouldn't have to be re-counted on every page visit.
        """
        self.create_labels(self.user, ['A', 'B'], "Group1")

        self.client.force_login(self.user)
        with (
            mock.patch(
                'labels.views.cacheable_source_image_counts.compute_function',
                return_value=dict(),
            ) as compute_mock_obj,
        ):
            self.get_label_main()
            # Called once
            self.assertEqual(compute_mock_obj.call_count, 1)

            self.get_label_main()
            # Not called again
            self.assertEqual(compute_mock_obj.call_count, 1)


@override_settings(LABEL_EXAMPLE_PATCHES_PER_PAGE=5)
class LabelMainPatchesTest(BaseLabelMainTest):
    """
    Test the example annotation patches used by the label detail page.
    """
    @classmethod
    def setUpTestData(cls):
        # Call the parent's setup (while still using this class as cls)
        super().setUpTestData()

        cls.user = cls.create_user()
        cls.source = cls.create_source(
            cls.user,
            default_point_generation_method=dict(type='simple', points=20),
        )

        cls.labels = cls.create_labels(
            cls.user, ['A', 'B'], "Group1")
        cls.create_labelset(cls.user, cls.source, cls.labels)
        cls.source.refresh_from_db()

        cls.image = cls.upload_image(cls.user, cls.source)

    def test_one_page_of_patches(self):
        annotations = {1: 'A', 2: 'A', 3: 'A', 4: 'B', 5: 'B'}
        self.add_annotations(self.user, self.image, annotations)

        response = self.get_example_patches()

        # 3 patch images
        self.assertEqual(self.patch_img_element_count(response), 3)
        # Is the last page of patches
        self.assertEqual(response['isLastPage'], True)

    def test_multiple_pages_of_patches(self):
        annotations = dict(zip(
            range(1, 10+1),
            ['B']*3 + ['A']*7
        ))
        self.add_annotations(self.user, self.image, annotations)

        # Page 1: 5 patch images
        response = self.get_example_patches()
        self.assertEqual(self.patch_img_element_count(response), 5)
        self.assertEqual(response['isLastPage'], False)

        # Page 2: 2 patch images
        response = self.get_example_patches(page=2)
        self.assertEqual(self.patch_img_element_count(response), 2)
        self.assertEqual(response['isLastPage'], True)

    def test_zero_patches(self):
        annotations = {1: 'B', 2: 'B'}
        self.add_annotations(self.user, self.image, annotations)

        response = self.get_example_patches()

        self.assertEqual(self.patch_img_element_count(response), 0)
        self.assertEqual(response['isLastPage'], True)

    @override_settings(
        LABEL_EXAMPLE_PATCHES_PER_PAGE=5,
        LABEL_EXAMPLE_PATCHES_PER_PAGE_GUEST=3,
    )
    def test_guest_page_size(self):
        annotations = dict(zip(
            range(1, 10+1),
            ['A']*10
        ))
        self.add_annotations(self.user, self.image, annotations)

        response = self.get_example_patches()
        self.assertEqual(self.patch_img_element_count(response), 5)

        response = self.get_example_patches_guest()
        self.assertEqual(self.patch_img_element_count(response), 3)

    def test_patch_order(self):
        with controlled_sort_hashes(seed=10, pk_sequence=[5,6,7,8]):
            self.add_annotations(
                self.user, self.image,
                annotations={1:'A', 2:'A', 3:'A', 4:'A'},
            )

        for point_number, sum in zip([1, 2, 3, 4], [15, 16, 17, 18]):
            expected_hash = EXPECTED_HASHES[sum]
            self.assertEqual(
                self.image.annotation_set.get(
                    point__point_number=point_number).scrambled_sort_key,
                expected_hash,
                f"Sort hash for point {point_number} should be as expected",
            )

        # Check patch order.

        response = self.get_example_patches()
        patches_soup = BeautifulSoup(response['patchesHtml'], 'html.parser')
        # This is based on the values in EXPECTED_HASHES.
        expected_order = [3, 2, 1, 4]

        for patch_index, thumbnail in enumerate(patches_soup.find_all('img')):
            patch_thumbnail_url = thumbnail.attrs['src']
            expected_point = self.image.point_set.get(
                point_number=expected_order[patch_index])
            expected_patch_path = get_patch_path(expected_point)

            self.assertIn(
                expected_patch_path, patch_thumbnail_url,
                f"The thumbnail URL at index {patch_index} should contain"
                f" (specifically, should end with) the patch path of the"
                f" expected point"
            )

    def test_cache(self):
        """
        Previous tests already tested when cache entry is
        absent.
        Here we'll test creating the cache entry and then
        querying again; should get the same page 1 patches,
        instead of a different random set.
        """
        annotations = dict(zip(
            range(1, 20+1),
            ['B']*3 + ['A']*17
        ))
        self.add_annotations(self.user, self.image, annotations)
        self.update_cache_and_get_result()

        # Get page 1 patches...
        response = self.get_example_patches()
        patches_soup = BeautifulSoup(response['patchesHtml'], 'html.parser')
        img_soups = patches_soup.find_all('img')
        thumbnail_urls = set([
            make_media_url_comparable(img_soup.attrs.get('src'))
            for img_soup in img_soups])

        # ...then get page 1 patches again, and it should
        # have the same thumbnail URLs, not necessarily in
        # the same order.
        response = self.get_example_patches()
        patches_soup = BeautifulSoup(response['patchesHtml'], 'html.parser')
        img_soups = patches_soup.find_all('img')
        self.assertSetEqual(
            thumbnail_urls,
            set([
                make_media_url_comparable(img_soup.attrs.get('src'))
                for img_soup in img_soups
            ]),
        )

        # A couple more checks to see that the cache entry's presence
        # doesn't break other cases.

        response = self.get_example_patches(page=2)
        self.assertEqual(
            self.patch_img_element_count(response), 5,
            msg="Page 2 should work")

        with override_settings(
            LABEL_EXAMPLE_PATCHES_PER_PAGE_GUEST=3,
        ):
            response = self.get_example_patches_guest()
            self.assertEqual(
                self.patch_img_element_count(response), 3,
                msg="Guest page size should work")

    def test_cache_with_deleted_annotations(self):
        annotations = dict(zip(
            range(1, 5+1),
            ['A']*5
        ))
        self.add_annotations(self.user, self.image, annotations)
        self.update_cache_and_get_result()

        # Delete 2 of the 5 annotations.
        for annotation in self.image.annotation_set.filter(
            point__point_number__in=[2, 4]
        ):
            annotation.delete()

        remaining_annotations = set(
            self.image.annotation_set.select_related('point'))
        expected_thumbnail_filenames = set([
            Path(get_patch_path(annotation.point)).name
            for annotation in remaining_annotations])

        response = self.get_example_patches()
        patches_soup = BeautifulSoup(response['patchesHtml'], 'html.parser')
        img_soups = patches_soup.find_all('img')
        actual_thumbnail_filenames = set([
            # src is a URL; get just the filename part.
            Path(urllib.parse.urlsplit(img_soup.attrs.get('src')).path).name
            for img_soup in img_soups])
        self.assertEqual(
            len(actual_thumbnail_filenames), 3,
            msg="Should show 3 patches")
        self.assertSetEqual(
            expected_thumbnail_filenames,
            actual_thumbnail_filenames,
            msg="Should show patches for just the annotations"
                " that still exist",
        )


class LabelMainPatchLinksTest(BaseLabelMainTest):
    """
    Test the links on the annotation patches.
    """
    @classmethod
    def setUpTestData(cls):
        # Call the parent's setup (while still using this class as cls)
        super().setUpTestData()

        cls.user = cls.create_user()
        cls.users_private_source = cls.create_source(
            cls.user,
            visibility=Source.VisibilityTypes.PRIVATE,
            default_point_generation_method=dict(type='simple', points=5),
        )

        cls.user2 = cls.create_user()
        cls.public_source = cls.create_source(
            cls.user2,
            visibility=Source.VisibilityTypes.PUBLIC,
            default_point_generation_method=dict(type='simple', points=5),
        )
        cls.other_private_source = cls.create_source(
            cls.user2,
            visibility=Source.VisibilityTypes.PRIVATE,
            default_point_generation_method=dict(type='simple', points=5),
        )

        # Create labels
        cls.labels = cls.create_labels(
            cls.user, ['A', 'B'], "Group1")

        # Add all labels to each source's labelset
        cls.create_labelset(cls.user2, cls.public_source, cls.labels)
        cls.public_source.refresh_from_db()
        cls.create_labelset(cls.user, cls.users_private_source, cls.labels)
        cls.users_private_source.refresh_from_db()
        cls.create_labelset(cls.user2, cls.other_private_source, cls.labels)
        cls.other_private_source.refresh_from_db()

        # Upload an image to each source
        cls.public_img = cls.upload_image(cls.user2, cls.public_source)
        cls.users_private_img = cls.upload_image(
            cls.user, cls.users_private_source)
        cls.other_private_img = cls.upload_image(
            cls.user2, cls.other_private_source)

    def test_dont_link_to_others_private_images(self):
        annotations = {1: 'A', 2: 'A', 3: 'A', 4: 'A'}
        self.add_annotations(self.user2, self.public_img, annotations)
        annotations = {1: 'A', 2: 'A'}
        self.add_annotations(self.user, self.users_private_img, annotations)
        annotations = {1: 'A'}
        self.add_annotations(self.user2, self.other_private_img, annotations)

        self.client.force_login(self.user)
        response = self.get_example_patches()

        # Patches shown: 4 + 2 + 1
        self.assertEqual(response['patchesHtml'].count('<img'), 7)
        # Patches with links: 4 + 2
        self.assertEqual(response['patchesHtml'].count('<a'), 6)


@override_settings(LABEL_EXAMPLE_PATCHES_PER_PAGE=80)
class LabelMainPatchQueriesTest(BaseLabelMainTest):

    @classmethod
    def setUpTestData(cls):
        # Call the parent's setup (while still using this class as cls)
        super().setUpTestData()

        cls.user = cls.create_user()
        cls.source = cls.create_source(
            cls.user,
            default_point_generation_method=dict(type='simple', points=20),
        )

        # All annotations will be of label A.
        cls.labels = cls.create_labels(
            cls.user, ['A'], "Group1")
        cls.create_labelset(cls.user, cls.source, cls.labels)
        cls.source.refresh_from_db()

        cls.images = []
        # 20*4 annotations
        for _ in range(4):
            image = cls.upload_image(cls.user, cls.source)
            cls.images.append(image)
            cls.add_annotations(cls.user, image)

    def test(self):
        # Should run less than 1 query per patch.
        with self.assert_queries_less_than(80):
            response = self.get_example_patches()

        self.assertEqual(self.patch_img_element_count(response), 80)


class LabelMainPatchIndexesTest(BaseLabelMainTest, IndexesMixin):

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()

        cls.user = cls.create_user()
        cls.source = cls.create_source(
            cls.user,
            default_point_generation_method=dict(type='simple', points=20),
        )

        cls.labels = cls.create_labels(
            cls.user, ['A', 'B'], "Group1")
        cls.create_labelset(cls.user, cls.source, cls.labels)
        cls.source.refresh_from_db()

        cls.img1 = cls.upload_image(cls.user, cls.source)
        cls.img2 = cls.upload_image(cls.user, cls.source)

    def test(self):
        self.add_annotations(self.user, self.img1)
        self.add_annotations(self.user, self.img2)

        with self.capture_queries() as cm:
            self.get_example_patches()

        self.assert_in_raw_query_explain(
            queries=cm.captured_queries,
            query_substrings=
                'ORDER BY "annotations_annotation"."scrambled_sort_key"',
            expected_explain_substring='anno_to_lbl_confirm_hsh_i',
        )


class PopularityTest(CnStandardTest):
    """Tests related to label popularity values."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = cls.create_user()
        cls.source = cls.create_source(
            cls.user,
            default_point_generation_method=dict(type='simple', points=2))

        cls.labels = cls.create_labels(
            cls.user, ['A', 'B'], "Group1")
        cls.label_a = cls.labels.get(name='A')

        cls.img = cls.upload_image(cls.user, cls.source)

    def test_zero_sources(self):
        # There's a labelset, but it doesn't have A
        self.create_labelset(
            self.user, self.source, self.labels.filter(name='B'))
        do_job('update_label_details')

        with context_scoped_cache():
            self.assertEqual(
                label_popularity(self.label_a.pk), 0,
                msg="0 sources should mean 0 popularity")

    def test_zero_annotations(self):
        # A is in a labelset
        self.create_labelset(self.user, self.source, self.labels)
        # There are annotations, but they're not of A
        self.add_annotations(self.user, self.img, {1: 'B'})
        do_job('update_label_details')

        with context_scoped_cache():
            self.assertEqual(
                label_popularity(self.label_a.pk), 0,
                msg="1 source and 0 annotations still should mean 0 popularity")

    def test_nonzero_annotations(self):
        # A is in a labelset
        self.create_labelset(self.user, self.source, self.labels)
        # A has annotations (by a quirk of the formula, it actually needs more
        # than 1 annotation to get non-0 popularity)
        self.add_annotations(self.user, self.img, {1: 'A', 2: 'A'})
        do_job('update_label_details')

        with context_scoped_cache():
            self.assertGreater(
                label_popularity(self.label_a.pk), 0,
                msg="Non-0 annotations should mean non-0 popularity")


class CalcificationRatesTest(BaseLabelMainTest, HtmlAssertionsMixin):
    """Label-main-page tests related to label calcification rates."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = cls.create_user()
        cls.source = cls.create_source(cls.user)

        cls.labels = cls.create_labels(
            cls.user, ['A', 'B'], "Group1")
        cls.label_a = cls.labels.get(name='A')
        cls.label_b = cls.labels.get(name='B')
        cls.label_dict = {'A': cls.label_a, 'B': cls.label_b}

    def create_table(self, region, rates_dict, name=None, description=None):
        rates_dict = {
            self.label_dict[label_code].pk:
            dict(mean=mean, lower_bound=mean-1, upper_bound=mean+1)
            for label_code, mean in rates_dict.items()
        }
        return create_global_calcify_table(
            region, rates_dict, name=name, description=description)

    def assert_calcify_rate_table_values(self, response, expected_values):
        response_soup = BeautifulSoup(response.content, 'html.parser')
        calcify_data_table_soup = response_soup.find(
            'dd', class_='calcification-rate-data').find('table')

        self.assert_table_values(
            calcify_data_table_soup,
            expected_values,
        )

    def test_no_data(self):
        """No calcification rate data for the label."""

        # 2 regions defined, but only label B gets rates
        self.create_table('Atlantic', {'B': 2})
        self.create_table('Indo-Pacific', {'B': 2})

        response = self.get_label_main()
        response_soup = BeautifulSoup(response.content, 'html.parser')
        calcify_data_soup = response_soup.find(
            'dd', class_='calcification-rate-data')

        self.assertEqual(
            "(Not available)",
            calcify_data_soup.get_text().strip(),
            msg="Should say rate data isn't available")

    def test_data_for_some_regions(self):
        """
        The label has calcification rate data for at least one, but not
        all of the regions.
        """
        self.create_table('Atlantic', {'B': 2})
        self.create_table('Indo-Pacific', {'A': 5, 'B': 2})

        response = self.get_label_main()
        self.assert_calcify_rate_table_values(
            response,
            [['Indo-Pacific', 5, 4, 6]]
        )

    def test_data_for_all_regions(self):
        """
        The label has calcification rate data for all regions.
        """
        self.create_table('Atlantic', {'A': 4, 'B': 2})
        self.create_table('Indo-Pacific', {'A': 5, 'B': 2})

        response = self.get_label_main()
        self.assert_calcify_rate_table_values(
            response,
            [
                ['Atlantic', 4, 3, 5],
                ['Indo-Pacific', 5, 4, 6],
            ]
        )

    def test_latest_table_takes_precedence(self):
        """
        Label has <region> data in multiple global tables; only use the
        latest table's data.
        """
        self.create_table('Atlantic', {'A': 4, 'B': 2})
        self.create_table('Atlantic', {'A': 3, 'B': 2})
        self.create_table('Indo-Pacific', {'A': 5, 'B': 2})

        response = self.get_label_main()
        self.assert_calcify_rate_table_values(
            response,
            [
                ['Atlantic', 3, 2, 4],
                ['Indo-Pacific', 5, 4, 6],
            ]
        )

    def test_data_only_in_old_table(self):
        """
        Label has <region> data only in an old global table; don't show any
        data.
        """
        self.create_table('Atlantic', {'A': 4, 'B': 2})
        self.create_table('Atlantic', {'B': 2})
        self.create_table('Indo-Pacific', {'A': 5, 'B': 2})

        response = self.get_label_main()
        self.assert_calcify_rate_table_values(
            response,
            [
                ['Indo-Pacific', 5, 4, 6],
            ]
        )

    def test_links_to_default_tables(self):
        """
        The calcification rates help dialog should have download links to the
        latest default tables.
        """
        atlantic_table_1 = self.create_table('Atlantic', {'B': 2})
        atlantic_table_2 = self.create_table('Atlantic', {'B': 1.5})
        indo_pacific_table = self.create_table('Indo-Pacific', {'A': 5, 'B': 2})

        response = self.get_label_main()
        response_soup = BeautifulSoup(response.content, 'html.parser')
        help_dialog_tag = response_soup.select('div.tutorial-message')[0]

        atlantic_1_download_url = reverse(
            'calcification:rate_table_download', args=[atlantic_table_1.pk])
        atlantic_2_download_url = reverse(
            'calcification:rate_table_download', args=[atlantic_table_2.pk])
        indo_pacific_download_url = reverse(
            'calcification:rate_table_download', args=[indo_pacific_table.pk])

        # Latest Atlantic table only, and Indo-Pacific table
        self.assertNotIn(
            atlantic_1_download_url,
            str(help_dialog_tag),
            msg="Atlantic table 1 download link should be absent")
        self.assertInHTML(
            f'<a href="{atlantic_2_download_url}">Table Name - Atlantic</a>',
            str(help_dialog_tag),
            msg_prefix="Atlantic table 2 download link should be present")
        self.assertInHTML(
            f'<a href="{indo_pacific_download_url}">'
            f'Table Name - Indo-Pacific</a>',
            str(help_dialog_tag),
            msg_prefix="Indo-Pacific table download link should be present")
