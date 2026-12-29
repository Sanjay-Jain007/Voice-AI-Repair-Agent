SELECT technician, slot, visit, name, status
FROM schedule s JOIN visits v ON v.id=s.visit
JOIN customers c ON c.id=v.customer
WHERE day=CURRENT_DATE+1 ORDER BY technician, slot;
