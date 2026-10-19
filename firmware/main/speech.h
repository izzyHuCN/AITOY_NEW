#pragma once

bool speech_init();
const char *speech_poll();
int speech_confidence();
void speech_arm();
void speech_after_playback();
void speech_gate_configure(int wake,int question);
void speech_gate_log();
void speech_set_always(bool on);
