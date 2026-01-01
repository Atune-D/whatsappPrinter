# Operations Runbook

## Table of Contents
1. [Daily Operations](#daily-operations)
2. [Common Issues](#common-issues)
3. [Kiosk Management](#kiosk-management)
4. [Maintenance Tasks](#maintenance-tasks)
5. [Emergency Procedures](#emergency-procedures)

## Daily Operations

### Morning Checklist
- [ ] Check all kiosks are online (heartbeat status)
- [ ] Verify printer/scanner status
- [ ] Check error logs for overnight issues
- [ ] Verify backend service health
- [ ] Check storage usage

### Monitoring Dashboard

Check these metrics:
- Print success rate (target: >95%)
- Average time from code entry to print (target: <30s)
- Scan success rate (target: >90%)
- Number of expired jobs
- Kiosk offline count

## Common Issues

### Issue: Code Not Found

**Symptoms**: User enters code, gets "Code not found" error

**Possible Causes**:
1. Code expired (>60 minutes old)
2. Typo in code
3. Redis cache issue

**Resolution**:
```bash
# Check if job exists in database
psql kiosk_db -c "SELECT * FROM jobs WHERE pickup_code='123456';"

# Check Redis
redis-cli GET "code:123456"

# If in DB but not Redis, resync:
# Job should auto-expire, ask user to resend document
```

### Issue: Printer Offline

**Symptoms**: Kiosk shows printer offline status

**Resolution**:
```bash
# On kiosk PC
lpstat -p
lpstat -r

# Restart CUPS if needed
sudo systemctl restart cups

# Re-enable printer
sudo cupsenable HP_LaserJet

# Test print
echo "test" | lp
```

### Issue: Scanner Not Responding

**Symptoms**: Scan operations fail or timeout

**Resolution**:
```bash
# Check scanner visibility
scanimage -L

# Check network connectivity to scanner
ping 192.168.1.100

# Restart SANE
sudo systemctl restart saned

# Power cycle scanner if needed
```

### Issue: Job Stuck in PRINTING

**Symptoms**: Job shows PRINTING for >30 minutes

**Resolution**:
```bash
# Check CUPS queue
lpstat -W not-completed

# Cancel stuck job
cancel <job-id>

# Update job state manually if needed:
psql kiosk_db -c "UPDATE jobs SET state='FAILED', error_message='Manual intervention' WHERE job_id='<uuid>';"
```

### Issue: Kiosk Not Sending Heartbeat

**Symptoms**: Kiosk shows offline in dashboard

**Resolution**:
```bash
# SSH to kiosk
ssh kiosk@kiosk-ip

# Check controller status
sudo systemctl status kiosk-controller

# Check logs
sudo journalctl -u kiosk-controller -n 100

# Restart if needed
sudo systemctl restart kiosk-controller
```

## Kiosk Management

### Adding a New Kiosk

1. Generate kiosk token:
```python
from app.core.security import security_service
from datetime import timedelta

kiosk_id = "kiosk_newlocation_001"
token = security_service.create_kiosk_token(kiosk_id, timedelta(days=365))
print(f"Kiosk ID: {kiosk_id}")
print(f"Token: {token}")
```

2. Run installation script on kiosk PC
3. Configure `.env` with kiosk_id and token
4. Start services
5. Test all three flows

### Rotating Kiosk Token

```python
# Generate new token
new_token = security_service.create_kiosk_token("kiosk_001", timedelta(days=365))

# Update on kiosk:
# 1. Edit /opt/kiosk-controller/.env
# 2. Restart: sudo systemctl restart kiosk-controller
```

### Removing a Kiosk

1. Stop services on kiosk PC
2. Remove from monitoring
3. Revoke token (implement token revocation list if needed)
4. Archive kiosk event logs

## Maintenance Tasks

### Weekly

**Database Cleanup**:
```bash
# Remove old completed jobs (>7 days)
psql kiosk_db -c "DELETE FROM jobs WHERE completed_at < NOW() - INTERVAL '7 days' AND state IN ('COMPLETED', 'FAILED', 'EXPIRED');"

# Remove old kiosk events (>30 days)
psql kiosk_db -c "DELETE FROM kiosk_events WHERE created_at < NOW() - INTERVAL '30 days';"
```

**Storage Cleanup**:
```bash
# Check S3/MinIO usage
# Remove expired objects
```

**Check Disk Space**:
```bash
# On each kiosk
df -h /tmp
# Should have >500MB free
```

### Monthly

**Security Updates**:
```bash
# Backend server
sudo apt update && sudo apt upgrade -y
sudo systemctl restart kiosk-backend

# Kiosk PCs
sudo apt update && sudo apt upgrade -y
sudo reboot  # Schedule during off-hours
```

**Database Backup**:
```bash
# Backup database
pg_dump kiosk_db > backup_$(date +%Y%m%d).sql

# Backup to remote location
rsync -av backup_*.sql backup-server:/backups/
```

**Review Logs**:
```bash
# Check for patterns
grep ERROR /var/log/kiosk-backend.log | tail -100
```

## Emergency Procedures

### Complete Backend Outage

1. Check service status:
```bash
sudo systemctl status kiosk-backend postgresql redis
```

2. Check logs:
```bash
sudo journalctl -u kiosk-backend -f
```

3. Restart services:
```bash
sudo systemctl restart postgresql redis kiosk-backend
```

4. If database corrupted:
```bash
# Restore from latest backup
psql kiosk_db < backup_latest.sql
```

### All Kiosks Offline

1. Check network connectivity
2. Check backend health endpoint
3. Verify kiosk tokens haven't expired
4. Check firewall rules

### WhatsApp Integration Down

1. Check Twilio status page
2. Verify webhook URL is accessible
3. Check Twilio credentials
4. Test with curl:
```bash
curl -X POST https://api.yourdomain.com/whatsapp/webhook \
  -H "Content-Type: application/json" \
  -d '{"test": "data"}'
```

### Data Breach Response

1. Immediately rotate all secrets:
   - Database passwords
   - Redis passwords
   - API keys
   - Kiosk tokens

2. Check access logs:
```bash
sudo grep -r "unauthorized" /var/log/
```

3. Investigate compromised data
4. Notify affected users if required
5. Document incident

## Useful Commands

### Check System Status
```bash
# All services
sudo systemctl status kiosk-backend kiosk-controller postgresql redis

# Backend health
curl https://api.yourdomain.com/health

# Controller health
curl http://localhost:7777/health
```

### View Logs
```bash
# Backend
sudo journalctl -u kiosk-backend -f

# Controller
sudo journalctl -u kiosk-controller -f

# Nginx
sudo tail -f /var/log/nginx/access.log
```

### Database Queries
```bash
# Job statistics
psql kiosk_db -c "SELECT state, COUNT(*) FROM jobs GROUP BY state;"

# Recent jobs
psql kiosk_db -c "SELECT job_id, pickup_code, state, created_at FROM jobs ORDER BY created_at DESC LIMIT 10;"

# Kiosk status
psql kiosk_db -c "SELECT kiosk_id, COUNT(*) as events, MAX(created_at) as last_seen FROM kiosk_events WHERE event_type='heartbeat' GROUP BY kiosk_id;"
```

### Performance Monitoring
```bash
# Database connections
psql kiosk_db -c "SELECT count(*) FROM pg_stat_activity;"

# Redis memory
redis-cli INFO memory

# Disk usage
df -h
```

## Contact Information

- **On-Call Engineer**: [phone/email]
- **Twilio Support**: [account details]
- **Hosting Provider**: [support contact]

