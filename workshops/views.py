from urllib.parse import quote_plus

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import LoginForm, ProfileImageForm, SignupForm, WorkshopForm
from .models import UserProfile, Workshop
from .permissions import can_manage_workshop, is_coordinator

WORKSHOPS_PER_PAGE = 5
DASHBOARD_PER_PAGE = 8


def build_page_items(paginator, page_obj):
    """Page numbers for the pager, with '…' gaps when there are many pages."""
    return [
        {"number": number, "ellipsis": not isinstance(number, int)}
        for number in paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1)
    ]


# --------------------------------------------------------------------------
# Public pages
# --------------------------------------------------------------------------
def home(request):
    today = timezone.localdate()
    upcoming = list(Workshop.objects.filter(session_date__gte=today).select_related("created_by")[:3])
    totals = Workshop.objects.aggregate(total=Count("id"), seats=Sum("seat_limit"))
    context = {
        "upcoming": upcoming,
        "next_workshop": upcoming[0] if upcoming else None,
        "total_workshops": totals["total"] or 0,
        "total_seats": totals["seats"] or 0,
        "total_speakers": Workshop.objects.order_by().values("speaker_name").distinct().count(),
    }
    return render(request, "workshops/home.html", context)


def workshop_list(request):
    query = request.GET.get("q", "").strip()
    workshops = Workshop.objects.all().select_related("created_by")
    if query:
        workshops = workshops.filter(
            Q(title__icontains=query) | Q(speaker_name__icontains=query) | Q(venue__icontains=query)
        )

    paginator = Paginator(workshops, WORKSHOPS_PER_PAGE)
    # get_page() never raises: bad values give page 1, out-of-range gives the last page.
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "page_items": build_page_items(paginator, page_obj),
        "query": query,
        "query_string": f"&q={quote_plus(query)}" if query else "",
    }
    return render(request, "workshops/workshop_list.html", context)


def workshop_detail(request, pk):
    workshop = get_object_or_404(Workshop.objects.select_related("created_by"), pk=pk)
    context = {
        "workshop": workshop,
        "can_manage": can_manage_workshop(request.user, workshop),
    }
    return render(request, "workshops/workshop_detail.html", context)


# --------------------------------------------------------------------------
# Workshop CRUD (login required)
# --------------------------------------------------------------------------
@login_required
def workshop_add(request):
    if request.method == "POST":
        form = WorkshopForm(request.POST)
        if form.is_valid():
            # Create: Workshop.objects.create()
            workshop = Workshop.objects.create(created_by=request.user, **form.cleaned_data)
            messages.success(request, f'"{workshop.title}" was added to the catalog.')
            return redirect(workshop.get_absolute_url())
        messages.error(request, "The workshop was not saved. Fix the highlighted fields and try again.")
    else:
        form = WorkshopForm()
    return render(request, "workshops/workshop_add.html", {"form": form})


@login_required
def workshop_edit(request, pk):
    # Read one record: Workshop.objects.get() (through get_object_or_404)
    workshop = get_object_or_404(Workshop, pk=pk)
    if not can_manage_workshop(request.user, workshop):
        raise PermissionDenied("You can only edit workshops that you created.")

    if request.method == "POST":
        form = WorkshopForm(request.POST, instance=workshop)
        if form.is_valid():
            workshop = form.save(commit=False)
            workshop.save()  # Update: object.save()
            messages.success(request, f'"{workshop.title}" was updated.')
            return redirect(workshop.get_absolute_url())
        messages.error(request, "Your changes were not saved. Fix the highlighted fields and try again.")
    else:
        form = WorkshopForm(instance=workshop)
    return render(request, "workshops/workshop_edit.html", {"form": form, "workshop": workshop})


@login_required
def workshop_delete(request, pk):
    workshop = get_object_or_404(Workshop, pk=pk)
    if not can_manage_workshop(request.user, workshop):
        raise PermissionDenied("You can only delete workshops that you created.")

    if request.method == "POST":
        title = workshop.title
        workshop.delete()  # Delete: object.delete()
        messages.success(request, f'"{title}" was deleted.')
        return redirect("workshops:dashboard")
    return render(request, "workshops/workshop_confirm_delete.html", {"workshop": workshop})


# --------------------------------------------------------------------------
# Accounts
# --------------------------------------------------------------------------
def signup(request):
    if request.user.is_authenticated:
        return redirect("workshops:dashboard")

    if request.method == "POST":
        form = SignupForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Welcome, {user.username}! Your account is ready.")
            return redirect("workshops:dashboard")
        messages.error(request, "We could not create your account. Fix the highlighted fields and try again.")
    else:
        form = SignupForm()
    return render(request, "workshops/signup.html", {"form": form})


class PortalLoginView(LoginView):
    template_name = "workshops/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        messages.success(self.request, f"Welcome back, {form.get_user().get_username()}.")
        return super().form_valid(form)


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out.")
    return redirect("workshops:home")


@login_required
def profile(request):
    user_profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        form = ProfileImageForm(request.POST, request.FILES, instance=user_profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile photo was updated.")
            return redirect("workshops:profile")
        messages.error(request, "The photo was not updated. See the message below.")
    else:
        form = ProfileImageForm(instance=user_profile)

    my_workshops = Workshop.objects.filter(created_by=request.user)
    context = {
        "form": form,
        "profile": user_profile,
        "my_workshops": my_workshops[:5],
        "my_workshop_count": my_workshops.count(),
    }
    return render(request, "workshops/profile.html", context)


# --------------------------------------------------------------------------
# Coordinator dashboard
# --------------------------------------------------------------------------
@login_required
def dashboard(request):
    coordinator = is_coordinator(request.user)
    workshops = Workshop.objects.all() if coordinator else Workshop.objects.filter(created_by=request.user)
    workshops = workshops.select_related("created_by")

    today = timezone.localdate()
    totals = workshops.aggregate(total=Count("id"), seats=Sum("seat_limit"))
    upcoming = workshops.filter(session_date__gte=today)

    paginator = Paginator(workshops, DASHBOARD_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "is_coordinator": coordinator,
        "page_obj": page_obj,
        "page_items": build_page_items(paginator, page_obj),
        "query_string": "",
        "total_workshops": totals["total"] or 0,
        "total_seats": totals["seats"] or 0,
        "upcoming_count": upcoming.count(),
        "next_workshop": upcoming.first(),
    }
    return render(request, "workshops/dashboard.html", context)
