-- Run once in Supabase: Dashboard > SQL Editor > New query > paste > Run.

create table if not exists students (
  student_id   bigint generated always as identity primary key,
  name         text not null,
  roll_number  text not null unique,
  department   text not null,
  created_at   timestamptz not null default now()
);

-- One row per enrolment image (a student has several).
create table if not exists face_embeddings (
  id          bigint generated always as identity primary key,
  student_id  bigint not null references students(student_id) on delete cascade,
  embedding   jsonb  not null,           -- 128 floats from dlib
  created_at  timestamptz not null default now()
);
create index if not exists face_embeddings_student_idx on face_embeddings(student_id);

create table if not exists attendance (
  id            bigint generated always as identity primary key,
  student_id    bigint not null references students(student_id) on delete cascade,
  att_date      date   not null,
  att_time      time   not null,
  status        text   not null default 'Present',
  session_label text   not null default 'Lecture',
  unique (student_id, att_date, session_label)   -- blocks duplicate marks in a session
);
create index if not exists attendance_date_idx on attendance(att_date);

create table if not exists app_users (
  id             bigint generated always as identity primary key,
  username       text not null unique,
  password_hash  text not null,          -- bcrypt
  role           text not null default 'teacher' check (role in ('admin','teacher')),
  created_at     timestamptz not null default now()
);

-- Biometric data: lock tables down. The app uses the service-role key on the server,
-- which bypasses RLS; the public anon key gets no access because no policies exist.
alter table students        enable row level security;
alter table face_embeddings enable row level security;
alter table attendance      enable row level security;
alter table app_users       enable row level security;
