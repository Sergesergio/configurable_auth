"""Stand-in SMS provider so tests can read the code that would have been texted."""


class RecordingSmsSender:
    messages = []

    def send(self, message):
        self.messages.append(message)
