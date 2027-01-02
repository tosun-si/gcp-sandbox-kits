-- Revenue per day: cancelled orders do not count.
SELECT
  DATE(created_at) AS day,
  COUNT(*) AS orders,
  SUM(amount_cents) AS revenue_cents
FROM `shop.orders`
WHERE status != 'cancelled'
GROUP BY day
ORDER BY day
