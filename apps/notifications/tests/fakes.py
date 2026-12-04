"""Stand-in providers used to prove adapters are replaceable."""


class RecordingEmailSender:
    messages = []

    def send(self, message):
        self.messages.append(message)


class RecordingSmsSender:
    messages = []

    def send(self, message):
        self.messages.append(message)
