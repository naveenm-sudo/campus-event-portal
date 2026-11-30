from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

admin.site.site_header = "Campus Workshops Administration"
admin.site.site_title = "Campus Workshops Admin"
admin.site.index_title = "Manage workshops and profiles"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("workshops.urls")),
    # Serves uploaded profile photos. Works with DEBUG on or off, which keeps the
    # project simple on Render. For heavy traffic use object storage (S3/R2) instead.
    re_path(
        r"^%s(?P<path>.*)$" % settings.MEDIA_URL.lstrip("/"),
        serve,
        {"document_root": settings.MEDIA_ROOT},
    ),
]
