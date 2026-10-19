"""Unit-aware arithmetic; prices must come from an approved, dated tariff version."""
from dataclasses import dataclass

def ceil_div(n,d):
    return (n+d-1)//d

@dataclass(frozen=True)
class Usage:
    audio_ms: int
    input_tokens: int
    output_tokens: int
    tts_units: int

    def validate(self):
        if any(type(v) is not int or v < 0 for v in self.__dict__.values()):
            raise ValueError('missing or invalid provider usage')

@dataclass(frozen=True)
class Tariff:
    version: str
    asr_micro_per_hour: int
    input_micro_per_million_tokens: int
    output_micro_per_million_tokens: int
    tts_micro_per_10000_units: int

    def cost(self, usage: Usage):
        usage.validate()
        prices = (self.asr_micro_per_hour,self.input_micro_per_million_tokens,
                  self.output_micro_per_million_tokens,self.tts_micro_per_10000_units)
        if not self.version or any(type(v) is not int or v < 0 for v in prices):
            raise ValueError('invalid tariff')
        return (ceil_div(usage.audio_ms*prices[0],3_600_000)
                +ceil_div(usage.input_tokens*prices[1],1_000_000)
                +ceil_div(usage.output_tokens*prices[2],1_000_000)
                +ceil_div(usage.tts_units*prices[3],10_000))

    def ceiling(self, limits: Usage, maximum_attempts=1):
        if type(maximum_attempts) is not int or not 1 <= maximum_attempts <= 2:
            raise ValueError('unbounded retry policy')
        return self.cost(limits)*maximum_attempts
