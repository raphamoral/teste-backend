class CartError(Exception):
    """Erro de domínio já associado ao status HTTP que deve ser devolvido."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
