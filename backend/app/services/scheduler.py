"""
Scheduler service for automated orchestration.

Uses APScheduler for periodic optimization checks.
"""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Global scheduler instance
_scheduler: BackgroundScheduler = None


def get_scheduler() -> BackgroundScheduler:
    """Get or create the global scheduler instance."""
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler()
    return _scheduler


def orchestration_tick():
    """
    Execute orchestration tick.
    
    This is the main scheduled job that checks for reoptimization needs.
    """
    from app.core.database import SessionLocal
    from app.services.orchestration import OrchestrationService
    from app.utils.invariants import check_all_invariants
    
    logger.info("ORCHESTRATION_TICK_START")
    
    db = SessionLocal()
    try:
        orchestration = OrchestrationService(db)
        result = orchestration.run_scheduled_optimization()
        
        if result:
            logger.info(
                f"ORCHESTRATION_TICK_RESULT: success={result.get('success')}, "
                f"route_plan={result.get('route_plan_id')}"
            )
        else:
            logger.info("ORCHESTRATION_TICK_RESULT: no_optimization_needed")
            
    except Exception as e:
        logger.error(f"ORCHESTRATION_TICK_ERROR: {str(e)}", exc_info=True)
    finally:
        db.close()


def start_scheduler():
    """Start the scheduler if orchestration is enabled."""
    if not settings.orchestration_enabled:
        logger.info("ORCHESTRATION_DISABLED: scheduler not started")
        return
    
    scheduler = get_scheduler()
    
    if scheduler.running:
        logger.warning("SCHEDULER_ALREADY_RUNNING")
        return
    
    # Add orchestration job
    scheduler.add_job(
        orchestration_tick,
        trigger=IntervalTrigger(seconds=settings.orchestration_interval_sec),
        id='orchestration_tick',
        name='Orchestration Tick',
        replace_existing=True,
        max_instances=1  # Prevent overlapping runs
    )
    
    # Add event listeners
    def job_executed(event):
        logger.info(f"SCHEDULER_JOB_EXECUTED: job_id={event.job_id}")
    
    def job_error(event):
        logger.error(
            f"SCHEDULER_JOB_ERROR: job_id={event.job_id}, exception={event.exception}"
        )
    
    scheduler.add_listener(job_executed, EVENT_JOB_EXECUTED)
    scheduler.add_listener(job_error, EVENT_JOB_ERROR)
    
    scheduler.start()
    logger.info(
        f"SCHEDULER_STARTED: interval={settings.orchestration_interval_sec}s"
    )


def stop_scheduler():
    """Stop the scheduler."""
    global _scheduler
    
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("SCHEDULER_STOPPED")


def is_scheduler_running() -> bool:
    """Check if scheduler is running."""
    return _scheduler is not None and _scheduler.running
