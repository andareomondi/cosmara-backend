from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny

from apps.core.permissions import IsSuperAdmin
from apps.gallery.models import GalleryEvent


class GallerySerializer(serializers.ModelSerializer):
    class Meta:
        model = GalleryEvent
        fields = ["id", "title", "description", "event_date", "image_url"]


class GalleryListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = GallerySerializer
    queryset = GalleryEvent.objects.all()


class StaffGalleryListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = GallerySerializer
    queryset = GalleryEvent.objects.all()


class StaffGalleryDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = GallerySerializer
    queryset = GalleryEvent.objects.all()
