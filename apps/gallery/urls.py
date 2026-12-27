from django.urls import path

from apps.gallery import views

urlpatterns = [path("", views.GalleryListView.as_view())]
