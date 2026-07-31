-- 014 | Event partition helper (monthly range partitions)
-- Creates monthly partitions for a partitioned parent table over a date range.
-- In production, schedule ensure_month_partitions(...) ahead of each month (pg_partman or cron).

create or replace function ensure_month_partitions(p_parent text, p_from date, p_months int)
returns void as $$
declare
  i int;
  m_start date;
  m_end   date;
  part    text;
begin
  for i in 0 .. (p_months - 1) loop
    m_start := date_trunc('month', p_from)::date + (i || ' months')::interval;
    m_end   := (m_start + interval '1 month')::date;
    part    := format('%s_%s', p_parent, to_char(m_start, 'YYYYMM'));
    execute format(
      'create table if not exists %I partition of %I for values from (%L) to (%L);',
      part, p_parent, m_start, m_end
    );
  end loop;
end
$$ language plpgsql;
