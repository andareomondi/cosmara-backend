from django.urls import path

from apps.weddings import views

urlpatterns = [
    path("", views.StaffWeddingListView.as_view()),
    path("<uuid:pk>/", views.StaffWeddingDetailView.as_view()),
    path("<uuid:pk>/contacted/", views.StaffWeddingContactedView.as_view()),
    path("<uuid:pk>/quote/", views.StaffWeddingQuoteView.as_view()),
    path("<uuid:pk>/close/", views.StaffWeddingCloseView.as_view()),
    path("<uuid:pk>/notes/", views.StaffWeddingNotesView.as_view()),
]
