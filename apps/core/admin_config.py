from django.contrib.admin.apps import AdminConfig


class CosmaraAdminConfig(AdminConfig):
    default_site = "apps.core.admin_site.CosmaraAdminSite"
