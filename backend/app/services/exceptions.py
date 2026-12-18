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

class AnswerGenerationFailed(Exception):
    pass

class AnswerGenerationStopped(Exception):
    pass
