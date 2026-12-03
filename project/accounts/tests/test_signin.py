from unittest import mock

from bs4 import BeautifulSoup
from django.contrib.auth.hashers import make_password
from django.test.client import Client
from django.urls import reverse

from errorlogs.models import ErrorLog
from lib.tests.utils import BasePermissionTest, CnStandardTest
from lib.tests.utils_selenium import BaseSeleniumTest
from ..hashers import SHA1PasswordHasher
from .bases import BaseAccountsTest


class PermissionTest(BasePermissionTest):

    def test_sign_in(self):
        url = reverse('login')
        template = 'registration/login.html'

        self.assertPermissionLevel(
            url, self.SIGNED_OUT, template=template)

    def test_sign_out(self):
        url = reverse('logout')
        template = 'registration/logged_out.html'

        # Can still access the sign-out view when already signed out. There's
        # not a major use case, but nothing inherently wrong with it either.
        self.assertPermissionLevel(
            url, self.SIGNED_OUT, post_data=dict(), template=template)


class SignInTest(BaseAccountsTest):

    @classmethod
    def setUpTestData(cls):
        # Call the parent's setup (while still using this class as cls)
        super().setUpTestData()

        cls.user = cls.create_user(
            username='testUsername', password='testPassword',
            email='tester@example.org')

    def test_sign_in_by_username(self):
        response = self.client.post(reverse('login'), dict(
            username='testUsername', password='testPassword',
        ))

        self.assert_sign_in_success(response, self.user)

    def test_sign_in_by_email(self):
        response = self.client.post(reverse('login'), dict(
            username='tester@example.org', password='testPassword',
        ))

        self.assert_sign_in_success(response, self.user)

    def test_nonexistent_username(self):
        response = self.client.post(reverse('login'), dict(
            username='notAUsername', password='testPassword',
        ))
        self.assertTemplateUsed(response, 'registration/login.html')
        self.assertContains(
            response,
            "The credentials you entered did not match our records."
            " Note that both fields may be case-sensitive.")

    def test_username_case_insensitive(self):
        # Different case on username = still succeeds.
        response = self.client.post(reverse('login'), dict(
            username='TESTUSERNAME', password='testPassword',
        ))

        self.assert_sign_in_success(response, self.user)

    def test_nonexistent_email(self):
        response = self.client.post(reverse('login'), dict(
            username='notanemail@example.org', password='testPassword',
        ))
        self.assertTemplateUsed(response, 'registration/login.html')
        self.assertContains(
            response,
            "The credentials you entered did not match our records."
            " Note that both fields may be case-sensitive.")

    def test_email_case_sensitive(self):
        # Different case on email = failure.
        response = self.client.post(reverse('login'), dict(
            username='TESTER@example.org', password='testPassword',
        ))
        self.assertTemplateUsed(response, 'registration/login.html')
        self.assertContains(
            response,
            "The credentials you entered did not match our records."
            " Note that both fields may be case-sensitive.")

    def test_wrong_password(self):
        response = self.client.post(reverse('login'), dict(
            username='testUsername', password='testPassWORD',
        ))
        self.assertTemplateUsed(response, 'registration/login.html')
        self.assertContains(
            response,
            "The credentials you entered did not match our records."
            " Note that both fields may be case-sensitive.")

    def test_sign_in_fail_if_user_inactive(self):
        # Register but don't activate.
        self.register(
            username='alice',
            email='alice123@example.com',
            password1='GreatBarrier',
            password2='GreatBarrier',
        )

        # Attempt to sign in as the new user.
        response = self.client.post(reverse('login'), dict(
            username='alice',
            password='GreatBarrier',
        ))
        # Should not work (we should still be at the login page with an error).
        self.assertTemplateUsed(response, 'registration/login.html')
        self.assertContains(response, "This account is inactive.")


class StaySignedInTest(BaseSeleniumTest):

    def setUp(self):
        super().setUp()

        self.user = self.create_user(
            username='testUsername', password='testPassword',
            email='tester@example.org')

    def test_stay_signed_in_true(self):
        self.login('testUsername', 'testPassword', stay_signed_in=True)
        session_cookie = self.selenium.get_cookie('sessionid')
        self.assertIn(
            'expiry', session_cookie, "Session cookie has an expiry time")

    def test_stay_signed_in_false(self):
        self.login('testUsername', 'testPassword', stay_signed_in=False)
        session_cookie = self.selenium.get_cookie('sessionid')
        self.assertNotIn(
            'expiry', session_cookie,
            "Session cookie doesn't have an expiry time,"
            " so the session will expire on browser close")


class SignInRedirectTest(BaseAccountsTest):

    @classmethod
    def setUpTestData(cls):
        # Call the parent's setup (while still using this class as cls)
        super().setUpTestData()

        cls.user = cls.create_user(
            username='testUsername', password='testPassword',
            email='tester@example.org')

    def test_sign_in_no_sources(self):
        response = self.client.post(
            reverse('login'),
            dict(username='testUsername', password='testPassword'),
            follow=True)

        self.assert_sign_in_success(response, self.user)
        self.assertTemplateUsed(
            response, 'sources/source_about.html',
            "Redirected to the About Sources page")

    def test_sign_in_with_sources(self):
        # Ensure the user is a member of at least one source
        self.create_source(self.user)
        # Sign in
        response = self.client.post(
            reverse('login'),
            dict(username='testUsername', password='testPassword'),
            follow=True)

        self.assert_sign_in_success(response, self.user)
        self.assertTemplateUsed(
            response, 'sources/source_list.html',
            "Redirected to the page that lists your sources")

    def test_sign_in_with_redirect_in_url(self):
        response = self.client.post(
            reverse('login') + '?next=' + reverse('profile_edit'),
            dict(username='testUsername', password='testPassword'),
            follow=True)

        self.assert_sign_in_success(response, self.user)
        self.assertTemplateUsed(
            response, 'profiles/profile_form.html',
            "Redirected to the location specified in the URL")


class PasswordTest(BaseAccountsTest):

    @classmethod
    def setUpTestData(cls):
        # Call the parent's setup (while still using this class as cls)
        super().setUpTestData()

        cls.user = cls.create_user(
            username='testUsername', password='testPassword',
            email='tester@example.org')

    def test_pbkdf2_is_default_hasher(self):
        self.assertTrue(self.user.password.startswith('pbkdf2_sha256$'))

    def test_pbkdf2_password(self):
        self.user.password = make_password(
            'testPassword', hasher='pbkdf2_sha256')
        self.user.save()

        # Sign in.
        response = self.client.post(
            reverse('login'),
            dict(username='testUsername', password='testPassword'))

        self.assert_sign_in_success(response, self.user)

    def test_sha1_password_fail(self):
        """SHA1 is too weak, so it's unsupported, as per Django 1.10+
        defaults."""
        # Hashers not specified in the settings have to be passed by class
        # instance, rather than by algorithm string.
        self.user.password = make_password(
            'testPassword', hasher=SHA1PasswordHasher())
        self.user.save()

        # Sign in.
        response = self.client.post(
            reverse('login'),
            dict(username='testUsername', password='testPassword'))

        self.assertTemplateUsed(response, 'registration/login.html')
        self.assertContains(
            response,
            "The credentials you entered did not match our records."
            " Note that both fields may be case-sensitive.")

    def test_pbkdf2_wrapped_sha1_password(self):
        self.user.password = make_password(
            'testPassword', hasher='pbkdf2_wrapped_sha1')
        self.user.save()

        # Sign in.
        response = self.client.post(
            reverse('login'),
            dict(username='testUsername', password='testPassword'))

        self.assert_sign_in_success(response, self.user)


def raise_runtime_error(*_args, **_kwargs):
    raise RuntimeError


class SensitiveVarsTest(CnStandardTest):

    @classmethod
    def setUpTestData(cls):
        # Call the parent's setup (while still using this class as cls)
        super().setUpTestData()

        cls.user = cls.create_user()

    def test_authenticate(self):
        # Our request is getting an exception on purpose (so it can be logged,
        # and so we can test the log contents), so don't crash the test when
        # such an exception happens.
        client = Client(raise_request_exception=False)

        # We specify a different password from other tests in this module, so
        # that the final assertNotIn() call is not sabotaged by the password
        # appearing in some surrounding test code.
        password = 'test_authenticate_password'
        with mock.patch(
            'accounts.auth_backends.validate_email', raise_runtime_error,
        ):
            client.post(
                reverse('login'),
                dict(username='testUsername', password=password))

        log = ErrorLog.objects.latest('pk')
        self.assertEqual(log.kind, "RuntimeError")

        errorlog_soup = BeautifulSoup(log.html, 'html.parser')
        traceback_ul = errorlog_soup.select('ul.traceback')[0]
        # Traceback frames with CoralNet code, not Django or other package code.
        traceback_first_party_frame_lis = traceback_ul.select('li.frame.user')

        authenticate_frame_li = None
        for frame_li in traceback_first_party_frame_lis:
            code_fname = frame_li.select('code.fname')[0]
            fname_text = code_fname.get_text()
            pre_context_ol = frame_li.select('ol.pre-context')[0]
            top_context_item = pre_context_ol.select('li')[0]
            top_context_text = top_context_item.get_text()
            if (
                fname_text.strip().endswith('accounts/auth_backends.py')
                and top_context_text.strip().startswith('def authenticate(')
            ):
                authenticate_frame_li = frame_li
                break
        self.assertIsNotNone(
            authenticate_frame_li,
            msg="Traceback should have a frame for the authenticate() method"
                " of auth_backends.py",
        )

        vars_table = authenticate_frame_li.select('table.vars')[0]
        password_tr = None
        for var_tr in vars_table.select('tbody > tr'):
            first_cell = var_tr.select('td')[0]
            if first_cell.get_text().strip() == 'password':
                password_tr = var_tr
                break
        self.assertIsNotNone(
            password_tr,
            msg="Variables table should have a row for the password variable"
                " of authenticate()",
        )

        password_display_cell = password_tr.select('td')[1]
        password_display = password_display_cell.get_text().strip()
        self.assertEqual(
            password_display,
            "'********************'",
            msg="Password value should be redacted due to the use of"
                " @sensitive_variables()",
        )

        self.assertNotIn(
            password,
            log.html,
            msg="The submitted password should be nowhere in the entire"
                " ErrorLog HTML",
        )


class SignOutTest(CnStandardTest):

    @classmethod
    def setUpTestData(cls):
        # Call the parent's setup (while still using this class as cls)
        super().setUpTestData()

        cls.user = cls.create_user()

    def test_sign_out(self):
        self.client.force_login(self.user)
        # Signed in
        self.assertIn('_auth_user_id', self.client.session)

        response = self.client.post(reverse('logout'), follow=True)
        self.assertTemplateUsed(response, 'registration/logged_out.html')
        # Signed out
        self.assertNotIn('_auth_user_id', self.client.session)
