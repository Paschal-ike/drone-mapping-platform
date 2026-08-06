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
        # Some exceptions (bare MemoryError, for one) carry no message text,
        # which would otherwise leave error_message empty and unhelpful.
        message = str(exc) or type(exc).__name__
        services.mark_failed(job, step_name, message)
        raise
    return job_id


@shared_task
def validate_uploaded_files(job_id):
    return _run_step(job_id, "validate", services.do_validate_uploaded_files)


@shared_task
def build_orthomosaic(job_id):
    return _run_step(job_id, "orthomosaic", services.do_build_orthomosaic)


@shared_task
def build_model(job_id):
    return _run_step(job_id, "model", services.do_build_model)


@shared_task
def finalize_survey(job_id):
    return _run_step(job_id, "finalize", services.do_finalize)
