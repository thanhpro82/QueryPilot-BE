-- Isolated database only. Apply 002, 003 and 009 first.
begin;
set local role service_role;
do $$
declare
  q uuid := gen_random_uuid();
  u uuid := gen_random_uuid();
  seed uuid := gen_random_uuid();
  draft uuid := gen_random_uuid();
  v extensions.vector := array_fill(1::real, ARRAY[1536])::extensions.vector;
begin
  insert into public.query_previews(query_id,user_id,conversation_id,snapshot)
  values(q,u,gen_random_uuid(),'{"status":"completed","_feedback":{"rating":"up"}}');
  insert into public.few_shot_examples(id,source,question_vi,sql_query,tables_used,difficulty,
    created_by,origin_query_id,status,sql_hash)
  values(draft,'feedback','question','select count(*) from orders','{orders}','medium',
    u,q,'pending','test-60');
  assert exists(select from public.few_shot_examples where id=draft and not is_verified);
  assert not exists(select from public.match_few_shot_examples(v,50) where id=draft);
  update public.query_previews set snapshot=jsonb_set(snapshot,'{_feedback,rating}','"down"') where query_id=q;
  assert (select feedback_withdrawn from public.few_shot_examples where id=draft);
  insert into public.few_shot_examples(source,question_vi,sql_query,tables_used,difficulty,
    created_by,origin_query_id,status,sql_hash)
  values('feedback','late','late','{orders}','medium',u,q,'pending','late');
  assert not exists(select from public.few_shot_examples where sql_hash='late');
  update public.query_previews set snapshot=jsonb_set(snapshot,'{_feedback,rating}','"up"') where query_id=q;
  assert not (select feedback_withdrawn from public.few_shot_examples where id=draft);
  update public.few_shot_examples set status='approved',is_verified=true,embedding=v,approved_by=u where id=draft;
  update public.query_previews set snapshot=jsonb_set(snapshot,'{_feedback,rating}','"down"') where query_id=q;
  assert exists(select from public.match_few_shot_examples(v,50) where id=draft);
  update public.few_shot_examples set status='disabled',is_verified=false where id=draft;
  assert not exists(select from public.match_few_shot_examples(v,50) where id=draft);
  update public.few_shot_examples set status='approved',is_verified=true,embedding=v where id=draft;
  assert exists(select from public.match_few_shot_examples(v,50) where id=draft);
  insert into public.few_shot_examples(id,question_vi,sql_query,tables_used,difficulty,is_verified,embedding)
    values(seed,'seed','seed','{orders}','easy',true,v);
  update public.few_shot_examples set status='disabled',is_verified=false where id=seed;
  insert into public.few_shot_examples(id,question_vi,sql_query,tables_used,difficulty,is_verified,embedding)
    values(seed,'seed','seed','{orders}','easy',true,v)
    on conflict(id) do update set is_verified=excluded.is_verified,embedding=excluded.embedding;
  assert (select status='disabled' and not is_verified from public.few_shot_examples where id=seed);
  q := gen_random_uuid();
  insert into public.query_previews(query_id,user_id,conversation_id,snapshot)
    values(q,u,gen_random_uuid(),'{"status":"completed","_feedback":{"rating":"up"}}');
  insert into public.few_shot_examples(source,question_vi,sql_query,tables_used,difficulty,
    created_by,origin_query_id,status,sql_hash)
  values('feedback','same SQL','select count(*) from orders','{orders}','medium',
    u,q,'pending','test-60') on conflict(sql_hash) do nothing;
  assert not exists(select from public.few_shot_examples where origin_query_id=q);
  insert into public.few_shot_examples(source,question_vi,sql_query,tables_used,difficulty,
    created_by,origin_query_id,status,sql_hash)
  values('feedback','other SQL','other','{orders}','medium',u,q,'pending','other');
  update public.few_shot_examples set status='rejected',reviewed_by=u where origin_query_id=q;
  assert (select status='rejected' and not is_verified from public.few_shot_examples where origin_query_id=q);
end;
$$;
rollback;
