alter table public.tips drop constraint tips_note_check, add constraint tips_note_check check (char_length(note) <= 400);
