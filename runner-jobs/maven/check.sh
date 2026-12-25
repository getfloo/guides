#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
image=maven:3.9.9-eclipse-temurin-21@sha256:3a4ab3276a087bf276f79cae96b1af04f53731bec53fb2e651aca79e4b10211e
repo=$(docker volume create)
trap 'docker volume rm "$repo" >/dev/null' EXIT

# Copy the same small source tree each time. Only the Maven repository survives.
replay() {
  COPYFILE_DISABLE=1 tar --no-xattrs -cf - pom.xml core/pom.xml core/src app/pom.xml app/src |
    docker run --rm -i --network "$1" -v "$repo:/cache" -w /project \
      --entrypoint bash "$image" -euc '
        tar -xf -
        check() {
          mvn -B -ntp -q -Dmaven.repo.local=/cache "$@" test
          for pair in core:PriceTest app:CartTest; do
            module=${pair%:*}
            suite=${pair#*:}
            grep -F "Tests run: 1, Failures: 0, Errors: 0, Skipped: 0" \
              "$module/target/surefire-reports/$suite.txt"
          done
        }
        case "$1" in
          cold) mvn -version; check; du -sh /cache ;;
          warm) check --offline ;;
          missing)
            # The volume belongs only to this test and is removed on exit.
            jar=/cache/junit/junit/4.13.2/junit-4.13.2.jar
            mv "$jar" "$jar.saved"
            if mvn -B -ntp -q -Dmaven.repo.local=/cache --offline test >missing.log 2>&1; then
              echo "unexpected success without JUnit" >&2
              exit 1
            fi
            grep -q "junit:junit:jar:4.13.2" missing.log
            grep -qi "offline" missing.log
            echo "offline build rejected a missing JUnit jar" ;;
        esac
      ' _ "$2"
}

replay bridge cold
replay none warm
replay none missing
