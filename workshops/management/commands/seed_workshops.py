from datetime import time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.utils import timezone

from workshops.models import Workshop
from workshops.permissions import COORDINATOR_GROUP

User = get_user_model()

# (title, speaker, days from today, start, end, venue, seats, description)
SAMPLE_WORKSHOPS = [
    ("Version Control with Git and GitHub", "Dr. Meera Nair", -12, time(10, 0), time(13, 0), "Lab 1, CS Block",
     40, "A hands-on introduction to branching, merging, pull requests and collaborative workflows on GitHub."),
    ("Research Methods for Computer Science", "Prof. Arvind Kulkarni", -4, time(14, 0), time(16, 30), "Seminar Hall A",
     80, "How to frame a research question, review literature and design experiments that others can reproduce."),
    ("Introduction to Docker and Containers", "Rohit Menon", 2, time(10, 0), time(12, 30), "Lab 2, CS Block",
     35, "Build, run and ship containerised applications. Bring a laptop with Docker Desktop installed."),
    ("Building REST APIs with Django", "Dr. Anita Rao", 5, time(11, 0), time(14, 0), "Lab 3, CS Block",
     30, "Design clean REST endpoints, serialise data and secure an API using Django and Django REST framework."),
    ("Machine Learning Foundations", "Prof. Sunil Deshpande", 8, time(9, 30), time(12, 30), "Seminar Hall B",
     90, "From linear regression to decision trees: the core ideas behind supervised learning, with Python notebooks."),
    ("Writing a Strong Thesis Proposal", "Dr. Kavya Iyer", 11, time(15, 0), time(17, 0), "Conference Room 2",
     25, "Structure a proposal, define scope and respond to reviewer feedback. Participants get a checklist template."),
    ("Cloud Deployment on Render and PythonAnywhere", "Nikhil Sharma", 14, time(10, 0), time(13, 0), "Lab 1, CS Block",
     40, "Take a Django project from your laptop to a live URL, including databases, static files and environment variables."),
    ("SQL Performance Tuning", "Dr. Farhan Ahmed", 18, time(14, 0), time(16, 0), "Lab 4, CS Block",
     30, "Read query plans, design indexes and avoid common ORM pitfalls with PostgreSQL."),
    ("Cybersecurity Essentials for Developers", "Prof. Leela Menon", 22, time(10, 30), time(13, 30), "Seminar Hall A",
     100, "OWASP Top 10, secure authentication and practical defences every web developer should know."),
    ("Data Visualisation with Python", "Dr. Priya Venkat", 27, time(11, 0), time(13, 0), "Lab 2, CS Block",
     35, "Turn raw data into clear charts with pandas, Matplotlib and Plotly, and learn when each chart type works."),
    ("Agile and Scrum in Student Projects", "Siddharth Rao", 33, time(15, 30), time(17, 30), "Conference Room 1",
     45, "Run sprints, stand-ups and retrospectives for your capstone team without the corporate jargon."),
    ("Open Source Contribution Day", "Dr. Meera Nair", 40, time(9, 0), time(16, 0), "Innovation Lab",
     50, "Find a good first issue, make your first pull request and get feedback from experienced maintainers."),
]


class Command(BaseCommand):
    help = "Creates demo users, the Coordinators group and 12 sample workshops (safe to run more than once)."

    def handle(self, *args, **options):
        group, _ = Group.objects.get_or_create(name=COORDINATOR_GROUP)
        group.permissions.set(
            Permission.objects.filter(content_type__app_label="workshops", content_type__model="workshop")
        )

        coordinator, created = User.objects.get_or_create(
            username="coordinator",
            defaults={"email": "coordinator@example.edu", "is_staff": True},
        )
        if created:
            coordinator.set_password("Coordinator@123")
            coordinator.save()
        coordinator.groups.add(group)

        student, created = User.objects.get_or_create(
            username="student",
            defaults={"email": "student@example.edu"},
        )
        if created:
            student.set_password("Student@123")
            student.save()

        today = timezone.localdate()
        new_count = 0
        for title, speaker, offset, start, end, venue, seats, description in SAMPLE_WORKSHOPS:
            _, was_created = Workshop.objects.get_or_create(
                title=title,
                defaults={
                    "speaker_name": speaker,
                    "session_date": today + timedelta(days=offset),
                    "start_time": start,
                    "end_time": end,
                    "venue": venue,
                    "seat_limit": seats,
                    "description": description,
                    "created_by": coordinator,
                },
            )
            new_count += int(was_created)

        self.stdout.write(self.style.SUCCESS(f"Added {new_count} sample workshop(s)."))
        self.stdout.write("Demo logins (change or delete these before a real deployment):")
        self.stdout.write("  coordinator / Coordinator@123  (staff, Coordinators group, can open /admin/)")
        self.stdout.write("  student     / Student@123      (regular user)")
