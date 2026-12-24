"""Routes that choose the language model of each use."""

from fastapi import APIRouter

from sports_api.guard import SessionDep
from sports_api.llm_profiles import ModelUse
from sports_api.model_choice import choose_model, forget_model, profiles_out, try_model
from sports_api.runtime import current_settings, current_time
from sports_api.schema_models import ModelProfileEdit, ModelProfilesOut, ModelTestOut
from sports_api.schemas import ErrorOut

# Part of ``admin_router``, which adds the errors that every operator route can give.
models_router = APIRouter()


@models_router.get("/api/v1/admin/models", response_model=ModelProfilesOut)
def model_profiles(session: SessionDep) -> ModelProfilesOut:
    """Say which model each use asks, where its key comes from, and what it spent today.

    Args:
        session: Database session.

    Returns:
        The profiles. A key is never part of them.
    """
    return profiles_out(session, current_settings(), current_time())


@models_router.put("/api/v1/admin/models/{use}", response_model=ModelProfilesOut)
def set_model(use: ModelUse, body: ModelProfileEdit, session: SessionDep) -> ModelProfilesOut:
    """Choose the provider, model, key, and daily budget of a use.

    Args:
        use: What the model is for.
        body: The choice.
        session: Database session.

    Returns:
        The profiles after the change.
    """
    choose_model(session, current_settings(), use, body, current_time())
    return profiles_out(session, current_settings(), current_time())


@models_router.delete("/api/v1/admin/models/{use}", response_model=ModelProfilesOut)
def reset_model(use: ModelUse, session: SessionDep) -> ModelProfilesOut:
    """Delete the choice and its key, so the environment decides again.

    Args:
        use: What the model is for.
        session: Database session.

    Returns:
        The profiles after the change.
    """
    forget_model(session, use)
    return profiles_out(session, current_settings(), current_time())


@models_router.post(
    "/api/v1/admin/models/{use}/test",
    response_model=ModelTestOut,
    responses={502: {"model": ErrorOut}},
)
def check_model(use: ModelUse, session: SessionDep) -> ModelTestOut:
    """Ask the model one small question. It spends one call of the budget.

    Args:
        use: What the model is for.
        session: Database session.

    Returns:
        The model and how long it took.
    """
    return try_model(session, current_settings(), use)
