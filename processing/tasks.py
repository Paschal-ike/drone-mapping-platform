import logging

from celery import shared_task

from processing import services
from processing.models import ProcessingJob

logger = logging.getLogger(__name__)


def _run_step(job_id, step_name, step_fn):
    job = ProcessingJob.objects.select_related("survey").get(pk=job_id)
    try:
        step_fn(job)
    except Exception as exc:
        logger.exception("Processing step '%s' failed for job %s", step_name, job_id)
        services.mark_failed(job, step_name, str(exc))
        raise
    return job_id


@shared_task
def validate_uploaded_files(job_id):
    return _run_step(job_id, "validate", services.do_validate_uploaded_files)


@shared_task
def extract_metadata(job_id):
    return _run_step(job_id, "metadata", services.do_extract_metadata)


@shared_task
def generate_previews(job_id):
    return _run_step(job_id, "previews", services.do_generate_previews)


@shared_task
def run_reconstruction(job_id):
    return _run_step(job_id, "reconstruction", services.do_run_reconstruction)


@shared_task
def finalize_survey(job_id):
    return _run_step(job_id, "finalize", services.do_finalize)
