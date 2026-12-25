from copy import deepcopy
from datetime import datetime, timezone, timedelta
from threading import RLock
from uuid import uuid4


JOURNEY_TTL_MINUTES = 15
REFRESH_COOLDOWN_SECONDS = 60
MAX_STORED_JOURNEYS = 50


class JourneyNotFoundError(Exception):
    pass


class JourneyCapacityError(Exception):
    pass


class RefreshInProgressError(Exception):
    pass


class RefreshCooldownError(Exception):

    def __init__(self, retry_after):

        self.retry_after = retry_after

        super().__init__(
            f"Retry after {retry_after} seconds."
        )


class JourneyStateManager:

    def __init__(self):

        self._journeys = {}
        self._lock = RLock()

    def _now(self):

        return datetime.now(timezone.utc)

    def _cleanup(self):

        now = self._now()

        expired = [

            journey_id

            for journey_id, record
            in self._journeys.items()

            if record["expires_at"] <= now
            and not record["refresh_in_progress"]
        ]

        for journey_id in expired:

            del self._journeys[journey_id]

    def create(self, journey):

        with self._lock:

            self._cleanup()

            if len(self._journeys) >= MAX_STORED_JOURNEYS:

                raise JourneyCapacityError(
                    "Journey storage capacity reached."
                )

            now = self._now()

            departure_time = datetime.fromisoformat(
                journey["request"]["departure_time"]
            )

            if departure_time.tzinfo is None:

                raise ValueError(
                    "Invalid departure timestamp."
                )

            expires_at = min(
                now + timedelta(
                    minutes=JOURNEY_TTL_MINUTES
                ),
                departure_time
            )

            if expires_at <= now:

                raise ValueError(
                    "Journey departure has passed."
                )

            journey_id = str(uuid4())

            stored_journey = deepcopy(journey)

            stored_journey["journey_id"] = journey_id

            stored_journey["journey_expires_at"] = (
                expires_at.isoformat()
            )

            self._journeys[journey_id] = {

                "journey": stored_journey,

                "created_at": now,

                "expires_at": expires_at,

                "last_refresh_attempt": None,

                "refresh_in_progress": False
            }

            return deepcopy(stored_journey)

    def get(self, journey_id):

        with self._lock:

            self._cleanup()

            record = self._journeys.get(journey_id)

            if (
                record is None
                or record["expires_at"] <= self._now()
            ):

                raise JourneyNotFoundError(
                    "Journey not found or expired."
                )

            return deepcopy(record["journey"])

    def begin_refresh(self, journey_id):

        with self._lock:

            self._cleanup()

            record = self._journeys.get(journey_id)

            now = self._now()

            if (
                record is None
                or record["expires_at"] <= now
            ):

                raise JourneyNotFoundError(
                    "Journey not found or expired."
                )

            if record["refresh_in_progress"]:

                raise RefreshInProgressError(
                    "Journey refresh already running."
                )

            last_attempt = record[
                "last_refresh_attempt"
            ]

            if last_attempt is not None:

                elapsed = (
                    now - last_attempt
                ).total_seconds()

                if elapsed < REFRESH_COOLDOWN_SECONDS:

                    remaining = (
                        REFRESH_COOLDOWN_SECONDS
                        - elapsed
                    )

                    raise RefreshCooldownError(
                        max(1, int(remaining + 0.999))
                    )

            record["refresh_in_progress"] = True

            record["last_refresh_attempt"] = now

            return deepcopy(record["journey"])

    def complete_refresh(
        self,
        journey_id,
        updated_journey
    ):

        with self._lock:

            record = self._journeys.get(journey_id)

            if record is None:

                raise JourneyNotFoundError(
                    "Journey not found."
                )

            if not record["refresh_in_progress"]:

                raise RuntimeError(
                    "No refresh is in progress."
                )

            if record["expires_at"] <= self._now():

                del self._journeys[journey_id]

                raise JourneyNotFoundError(
                    "Journey expired during refresh."
                )

            updated = deepcopy(updated_journey)

            updated["journey_id"] = journey_id

            updated["journey_expires_at"] = (
                record["expires_at"].isoformat()
            )

            record["journey"] = updated

            record["refresh_in_progress"] = False

            return deepcopy(updated)

    def cancel_refresh(self, journey_id):

        with self._lock:

            record = self._journeys.get(journey_id)

            if record is not None:

                record["refresh_in_progress"] = False

            self._cleanup()

    def count(self):

        with self._lock:

            self._cleanup()

            return len(self._journeys)


journey_state = JourneyStateManager()