class GeminiService:
    def summarize(self, text: str) -> str:
        text = " ".join(text.split())
        if not text:
            return "No summary available."
        return text[:220]

    def draft(self, *, goal: str, context: dict) -> str:
        name = context.get("contact_name", "there")
        return f"Hi {name}, {goal}".strip()
