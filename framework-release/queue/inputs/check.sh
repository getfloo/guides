set -eu
export APP_ENV=testing LOG_CHANNEL=null DB_CONNECTION=pgsql DB_HOST=/s DB_USERNAME=postgres CACHE_STORE=array SESSION_DRIVER=array QUEUE_CONNECTION=database
generate_key() { php -r 'echo "base64:",base64_encode(random_bytes(32));'; }
webkey=$(generate_key)
other=$(generate_key)
export APP_KEY="$webkey" DB_DATABASE=producer
php artisan --version
for db in producer other; do
 DB_DATABASE=$db php artisan migrate --force --quiet
 DB_DATABASE=$db php probe.php init
done
check_case() {
 name=$1; key=$2; db=$3; expected=$4
 php probe.php push "$name"
 APP_KEY="$key" DB_DATABASE="$db" php artisan queue:work database --once --tries=1 --sleep=0 --timeout=8 --quiet
 if [ "$name" = other_database ]; then
  php probe.php check "$name" "$expected" 0
 else
  php probe.php check "$name" "$expected"
 fi
 if [ "$name" = other_database ]; then
  # Point a fresh worker at the producer. Do not dispatch a second job.
  php artisan queue:work database --once --tries=1 --sleep=0 --timeout=8 --quiet
  php probe.php check "$name" 0,0,1
 fi
 php probe.php reset
}
check_case healthy "$webkey" producer 0,0,1
check_case wrong_key "$other" producer 0,1,0
check_case other_database "$webkey" other 1,0,0
check_case plain "$other" producer 0,0,1
php probe.php push retry
for n in 1 2 3; do
 APP_KEY="$other" php artisan queue:work database --once --tries=3 --sleep=0 --backoff=0 --timeout=8 --quiet
 if [ "$n" = 3 ]; then php probe.php check retry 0,1,0; else php probe.php check retry 1,0,0 "$n"; fi
done
# Retry only the known failed job on the producer database, using the original key.
failed_id=$(php probe.php failed-id)
test -n "$failed_id"
php artisan queue:retry "$failed_id" --quiet
php probe.php check retry 1,0,0 0
php artisan queue:work database --once --tries=3 --sleep=0 --timeout=8 --quiet
php probe.php check retry 0,0,1
echo "Recovered the original failed job with one receipt"
