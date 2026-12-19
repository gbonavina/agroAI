class EmailAlreadyExists(Exception):
    pass

class InvalidCredentials(Exception):
    pass

class InactiveUser(Exception):
    pass

class InvalidToken(Exception):
    pass

class ExpiredSignature(InvalidToken):
    pass

class WrongTokenType(Exception):
    pass

class FarmNotFound(Exception):
    pass

class FieldNotFound(Exception):
    pass

class SeasonNotFound(Exception):
    pass

class InvalidSeasonDates(Exception):
    pass

class ConversationNotFound(Exception):
    pass

class QuestionLimitReached(Exception):
    def __init__(self, retry_after: int):
        super().__init__()
        self.retry_after = retry_after  # segundos até poder perguntar de novo

class AnswerGenerationFailed(Exception):
    pass

class AnswerGenerationStopped(Exception):
    pass

class ForecastUnavailable(Exception):
    pass

class FarmLocationUnknown(Exception):
    pass
