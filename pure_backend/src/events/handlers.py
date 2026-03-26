from src.database import AsyncSessionLocal
from src.models.notification import NotificationEventType
from src.models.user import UserRole
from src.repositories.user_repository import UserRepository
from src.services.notification_service import NotificationService


async def handle_project_submitted(payload: dict) -> None:
    async with AsyncSessionLocal() as session:
        user_repository = UserRepository(session)
        notification_service = NotificationService(session)
        reviewers = await user_repository.list_by_role(UserRole.reviewer)
        for reviewer in reviewers:
            await notification_service.send_notification(
                recipient_id=reviewer.id,
                event_type=NotificationEventType.pending_approval,
                object_id=payload["project_id"],
                title="Project Pending Review",
                message=f"Project '{payload['title']}' has been submitted and awaits your review.",
                related_object_type="project",
            )


async def handle_project_reviewed(payload: dict) -> None:
    async with AsyncSessionLocal() as session:
        notification_service = NotificationService(session)
        await notification_service.send_notification(
            recipient_id=payload["applicant_id"],
            event_type=NotificationEventType.review_completed,
            object_id=payload["project_id"],
            title="Project Review Update",
            message=f"Your project '{payload['title']}' has been {payload['status']}.",
            related_object_type="project",
        )


async def handle_high_value_return(payload: dict) -> None:
    async with AsyncSessionLocal() as session:
        user_repository = UserRepository(session)
        notification_service = NotificationService(session)

        recipients = await user_repository.list_by_role(UserRole.store_manager)
        if not recipients:
            recipients = await user_repository.list_by_role(UserRole.admin)

        for recipient in recipients:
            await notification_service.send_notification(
                recipient_id=recipient.id,
                event_type=NotificationEventType.budget_alert,
                object_id=payload["order_id"],
                title="High-Value Return Alert",
                message=(
                    f"A return of {payload['amount']} was processed for order {payload['order_number']}."
                ),
                related_object_type="order",
            )


async def handle_project_deactivated(payload: dict) -> None:
    async with AsyncSessionLocal() as session:
        notification_service = NotificationService(session)
        await notification_service.send_notification(
            recipient_id=payload["applicant_id"],
            event_type=NotificationEventType.contract_expiration,
            object_id=payload["project_id"],
            title="Project Deactivated",
            message=f"Your project '{payload['title']}' has been deactivated.",
            related_object_type="project",
        )
