import logging

from celery import shared_task

from uploads import services
from uploads.models import ArchiveImportJob

logger = logging.getLogger(__name__)


@shared_task
def import_archive(job_id):
    job = ArchiveImportJob.objects.select_related("survey", "triggered_by").get(pk=job_id)
    try:
        services.run_archive_import(job)
    except Exception:
        logger.exception("Archive import failed for job %s", job_id)
        raise
    return job_id
