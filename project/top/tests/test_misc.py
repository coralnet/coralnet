from django.urls import reverse

from lib.tests.utils import BasePermissionTest


class PermissionTest(BasePermissionTest):
    """
    Test permission to misc. pages.
    """
    def test_about(self):
        url = reverse('about')
        template = 'top/about.html'

        self.assertPermissionLevel(url, self.SIGNED_OUT, template=template)

    def test_privacy_policy(self):
        url = reverse('privacy_policy')
        template = 'lib/markdown_article.html'

        self.assertPermissionLevel(url, self.SIGNED_OUT, template=template)

    def test_release(self):
        url = reverse('release')
        template = 'lib/markdown_article.html'

        self.assertPermissionLevel(url, self.SIGNED_OUT, template=template)

    def test_admin_tools(self):
        url = reverse('admin_tools')
        template = 'top/admin_tools.html'

        self.assertPermissionLevel(
            url, self.SUPERUSER, template=template,
            deny_type=self.REQUIRE_LOGIN)
