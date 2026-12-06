from django.conf import settings
from django.contrib.auth.decorators import permission_required
from django.http import HttpResponseServerError
from django.shortcuts import render, get_object_or_404
from django.template import loader
from django.template.exceptions import TemplateDoesNotExist
from django.views.generic import View

from sources.models import Source


class StaticMarkdownView(View):
    """
    View for a static page whose content is defined as Markdown.
    The Markdown file should live in a template folder.
    """
    page_title = None
    template_name = None

    def get(self, request, *args, **kwargs):
        markdown_template = loader.get_template(self.template_name)
        html_context = {
            'title': self.page_title,
            'markdown_content': markdown_template.render(),
        }
        return render(
            request, 'lib/markdown_article.html', html_context)


def handler500(request, template_name='500.html'):
    try:
        template = loader.get_template(template_name)
    except TemplateDoesNotExist:
        return HttpResponseServerError(
            '<h1>Server Error (500)</h1>', content_type='text/html')
    return HttpResponseServerError(template.render({
        'request': request,
        'forum_link': settings.FORUM_LINK,
    }))


@permission_required('is_superuser')
def error_500_test(request):
    """
    View to test 500 internal server errors. It's superuser-only to prevent
    abuse (i.e. clogging up admins' inboxes).
    """
    raise Exception("You entered the 500-error test view.")


@permission_required('is_superuser')
def nav_test(request, source_id):
    """
    Test page for a new navigation header layout.
    """
    source = get_object_or_404(Source, id=source_id)
    return render(request, 'lib/nav_test.html', {
        'source': source,
    })
