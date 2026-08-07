import shutil

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from audit.models import AuditLogEntry
from projects import services as project_services
from projects.models import Project
from surveys import services as survey_services


class Command(BaseCommand):
    help = (
        "Wipes all Project data (cascading to Sites/Surveys/Uploads/ProcessingJobs/"
        "Measurements), clears the audit log, deletes orphaned files under "
        "private_media/surveys/, and seeds one fresh dummy Project > Site > Survey "
        "for manually testing project/site/survey creation and uploads."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--owner",
            default="pm1",
            help="Username to own the new dummy project (default: pm1).",
        )
        parser.add_argument(
            "--noinput",
            action="store_true",
            help="Skip the confirmation prompt.",
        )

    def handle(self, *args, **options):
        owner_username = options["owner"]
        try:
            owner = User.objects.get(username=owner_username)
        except User.DoesNotExist:
            raise CommandError(f"No user named {owner_username!r}. Pass --owner with an existing username.")

        project_count = Project.objects.count()
        audit_count = AuditLogEntry.objects.count()

        if not options["noinput"]:
            self.stdout.write(
                self.style.WARNING(
                    f"This will permanently delete {project_count} project(s) (and everything under "
                    "them -- sites, surveys, uploads, processing jobs, measurements), "
                    f"{audit_count} audit log entries, and all files under private_media/surveys/. "
                    "User accounts are not affected."
                )
            )
            if input("Type 'yes' to continue: ").strip().lower() != "yes":
                self.stdout.write("Aborted.")
                return

        with transaction.atomic():
            AuditLogEntry.objects.all().delete()
            Project.objects.all().delete()

        media_root = settings.PRIVATE_MEDIA_ROOT / "surveys"
        locked = []
        if media_root.exists():
            shutil.rmtree(media_root, onexc=lambda func, path, exc: locked.append(path))
        media_root.mkdir(parents=True, exist_ok=True)
        if locked:
            self.stdout.write(
                self.style.WARNING(
                    f"Could not delete {len(locked)} file(s) still open in another process "
                    "(e.g. a running dev server that served them) -- left in place:"
                )
            )
            for path in locked:
                self.stdout.write(f"  - {path}")

        project = project_services.create_project(
            name="Demo Project",
            description="Seeded by reset_demo_data for manual testing.",
            created_by=owner,
        )
        site = project_services.create_site(
            project=project,
            name="Demo Site",
            description="",
            location="",
            latitude=None,
            longitude=None,
            created_by=owner,
        )
        survey = survey_services.create_survey(
            site=site,
            name="Demo Survey",
            notes="",
            flown_at=None,
            created_by=owner,
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Created Project #{project.pk} \"{project.name}\" > Site #{site.pk} \"{site.name}\" "
                f"> Survey #{survey.pk} \"{survey.name}\" (owner: {owner.username})."
            )
        )
        self.stdout.write(f"Upload files at: /uploads/surveys/{survey.pk}/")
