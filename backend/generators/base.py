from abc import ABC, abstractmethod


class TextGenerator(ABC):

    @abstractmethod
    def generate_ad(self, brief, channel):
        pass

    @abstractmethod
    def generate_landing_page(self, brief):
        pass

    @abstractmethod
    def generate_registration_form(self, brief):
        pass