class EmailAlreadyExists(Exception):
    pass

class InvalidCredentials(Exception):
    pass

class InactiveUser(Exception):
    pass

class InvalidToken(Exception):
    pass

class ExpiredSignature(Exception):
    pass

class WrongTokenType(Exception):
    pass