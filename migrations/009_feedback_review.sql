-- BE #60. Apply after 008, before deploying the new backend or running the indexer.
begin;
alter table public.few_shot_examples
  drop constraint if exists few_shot_examples_source_check,
  add column if not exists status text,
  add column if not exists original_question text,
  add column if not exists origin_query_id uuid,
  add column if not exists approved_by uuid,
  add column if not exists reviewed_by uuid,
  add column if not exists sql_hash text,
  add column if not exists sample_rows jsonb not null default '[]',
  add column if not exists similar_example jsonb,
  add column if not exists feedback_withdrawn boolean not null default false;

update public.few_shot_examples set source='feedback' where source='user_feedback';
update public.few_shot_examples
set status=case when is_verified then 'approved'
                when source='feedback' then 'rejected' else 'disabled' end
where status is null;

alter table public.few_shot_examples
  alter column status set not null,
  add constraint few_shot_examples_source_check check (source in ('feedback','curated','admin')),
  drop constraint if exists few_shot_review_state;
alter table public.few_shot_examples add constraint few_shot_review_state check (
  status in ('pending','approved','rejected','disabled')
  and is_verified = (status='approved')
  and (status not in ('pending','rejected') or source='feedback')
  and jsonb_array_length(sample_rows) <= 3
);

create unique index if not exists few_shot_unique_sql on public.few_shot_examples(sql_hash);
create unique index if not exists few_shot_unique_origin on public.few_shot_examples(origin_query_id);
create index if not exists few_shot_review_list on public.few_shot_examples(status,created_at desc,id desc);

-- Seed upserts intentionally omit status. Only explicit review transitions may
-- change visibility. Serialize new feedback with changes to its original rating.
create or replace function public.guard_few_shot_review()
returns trigger language plpgsql security invoker set search_path=pg_catalog as $$
begin
  if tg_op='INSERT' then
    if new.source='feedback' then
      if new.status is distinct from 'pending' or new.is_verified or new.embedding is not null
         or new.sql_hash is null then
        raise exception 'Invalid feedback proposal';
      end if;
      perform 1 from public.query_previews
        where query_id=new.origin_query_id and user_id=new.created_by
          and snapshot->>'status'='completed' and snapshot#>>'{_feedback,rating}'='up'
        for update;
      if not found then return null; end if;
    else
      new.status := case when new.is_verified then 'approved' else 'disabled' end;
    end if;
  elsif new.status=old.status then
    new.is_verified := old.is_verified;
  elsif not (
    (old.status='pending' and new.status in ('approved','rejected')) or
    (old.status='approved' and new.status='disabled') or
    (old.status='disabled' and new.status='approved')
  ) then
    raise exception 'Invalid review transition';
  elsif new.status='approved' and new.embedding is null then
    raise exception 'Missing embedding';
  end if;
  new.updated_at := clock_timestamp();
  return new;
end;
$$;
drop trigger if exists guard_few_shot_review on public.few_shot_examples;
create trigger guard_few_shot_review before insert or update on public.few_shot_examples
  for each row execute function public.guard_few_shot_review();

create or replace function public.sync_feedback_withdrawal()
returns trigger language plpgsql security invoker set search_path=pg_catalog as $$
begin
  update public.few_shot_examples set feedback_withdrawn =
    (new.snapshot#>>'{_feedback,rating}' = 'down')
  where origin_query_id=new.query_id and created_by=new.user_id and status='pending';
  return new;
end;
$$;
drop trigger if exists sync_feedback_withdrawal on public.query_previews;
create trigger sync_feedback_withdrawal after update of snapshot on public.query_previews
  for each row when (
    new.snapshot#>>'{_feedback,rating}' in ('up','down')
    and old.snapshot#>>'{_feedback,rating}' is distinct from new.snapshot#>>'{_feedback,rating}'
  ) execute function public.sync_feedback_withdrawal();
revoke all on function public.guard_few_shot_review() from public, anon, authenticated;
revoke all on function public.sync_feedback_withdrawal() from public, anon, authenticated;
notify pgrst, 'reload schema';
commit;
