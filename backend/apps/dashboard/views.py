from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsEmployeeOrAdmin

from .services import get_dashboard_overview


class DashboardOverviewView(APIView):
    permission_classes = [IsEmployeeOrAdmin]

    def get(self, request):
        return Response(get_dashboard_overview(request.user))
