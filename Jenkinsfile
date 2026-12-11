pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    // Values below are NOT secrets. Nothing here may hold a password, token or API key.
    // The Docker Hub token comes from the 'dockerhub-token' Jenkins credential.
    // Per-environment values (URLs, admin emails, BHASHINI keys) come from a Jenkins
    // "Secret file" credential named 'samajh-env' (copy of .env.example, filled in).
    environment {
        DOCKER_USER = 'nonomoneysingh00'
        FRONTEND_IMAGE = 'docker.io/nonomoneysingh00/super:frontend'
        BACKEND_IMAGE  = 'docker.io/nonomoneysingh00/super:backend'
        FRONTEND_CONTAINER = 'super-frontend'
        BACKEND_CONTAINER  = 'super-backend'
        DOCKER_NETWORK = 'super-network'
        GITHUB_REPO = 'https://github.com/Kevaljo/SUPER.git'
        PODMAN_DNS = '10.89.0.1'
        // Rootless Podman needs this for published ports below 1024 on some hosts.
        // 8080 is above 1024, so it is only a safety net.
        FORWARDED_ALLOW_IPS = '172.30.0.0/16'
    }

    stages {
        stage('Checkout') {
            steps {
                git branch: 'master', url: "${GITHUB_REPO}"
            }
        }

        stage('Backend tests') {
            steps {
                sh '''
                    set -e
                    cd backend
                    python3 -m venv .venv
                    . .venv/bin/activate
                    pip install --quiet -r requirements.txt
                    python -m pytest -q
                '''
            }
        }

        stage('Build images') {
            steps {
                sh '''
                    set -e
                    podman build -f backend/Dockerfile  -t "$BACKEND_IMAGE"  .
                    podman build -f frontend/Dockerfile --build-arg PODMAN_DNS="$PODMAN_DNS" -t "$FRONTEND_IMAGE" .
                '''
            }
        }

        stage('Push images') {
            steps {
                withCredentials([string(credentialsId: 'dockerhub-token', variable: 'DOCKER_TOKEN')]) {
                    sh '''
                        set -e
                        echo "$DOCKER_TOKEN" | podman login -u "$DOCKER_USER" --password-stdin docker.io
                        podman push "$BACKEND_IMAGE"
                        podman push "$FRONTEND_IMAGE"
                    '''
                }
            }
        }

        stage('Deploy') {
            steps {
                // Secrets never appear on the command line (unlike `-e KEY=value`), so they
                // are not visible in `ps` or in the Jenkins log.
                withCredentials([
                    string(credentialsId: 'dockerhub-token', variable: 'DOCKER_TOKEN'),
                    file(credentialsId: 'samajh-env', variable: 'SAMAJH_ENV')
                ]) {
                    sh '''
                        set -e

                        podman network exists "$DOCKER_NETWORK" || podman network create "$DOCKER_NETWORK"

                        # NEVER delete this volume. It holds samajh.db (accounts, sessions,
                        # audit trail) and every published guide. `volume create` is a no-op
                        # when it already exists.
                        podman volume exists backend-runtime || podman volume create backend-runtime

                        # Pull before removing anything, so a failed pull leaves the running
                        # site untouched.
                        podman pull "$BACKEND_IMAGE"
                        podman pull "$FRONTEND_IMAGE"

                        echo "$DOCKER_TOKEN" | podman login -u "$DOCKER_USER" --password-stdin docker.io

                        podman rm -f "$FRONTEND_CONTAINER" >/dev/null 2>&1 || true
                        podman rm -f "$BACKEND_CONTAINER"  >/dev/null 2>&1 || true

                        # Backend: no published port. Reachable only from nginx on the
                        # network, via the alias "backend".
                        podman run -d \
                            --name "$BACKEND_CONTAINER" \
                            --network "$DOCKER_NETWORK" \
                            --network-alias backend \
                            --restart unless-stopped \
                            --env-file "$SAMAJH_ENV" \
                            -e TRUST_FORWARDED_FOR=true \
                            -e FORWARDED_ALLOW_IPS="$FORWARDED_ALLOW_IPS" \
                            -v backend-runtime:/app/backend/app/runtime \
                            "$BACKEND_IMAGE"

                        # Frontend: the only publicly published port.
                        podman run -d \
                            --name "$FRONTEND_CONTAINER" \
                            --network "$DOCKER_NETWORK" \
                            --restart unless-stopped \
                            -p 8080:80 \
                            "$FRONTEND_IMAGE"

                        podman logout docker.io || true
                    '''
                }
            }
        }

        stage('Verify') {
            steps {
                sh '''
                    set -e

                    # 1. Containers report healthy (the HEALTHCHECK really ran).
                    for CONTAINER in "$BACKEND_CONTAINER" "$FRONTEND_CONTAINER"; do
                        for attempt in $(seq 1 45); do
                            HEALTH=$(podman inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$CONTAINER")
                            if [ "$HEALTH" = "healthy" ]; then break; fi
                            if [ "$HEALTH" = "unhealthy" ]; then
                                echo "FAILED: $CONTAINER is unhealthy"
                                podman logs --tail 80 "$CONTAINER"
                                exit 1
                            fi
                            sleep 4
                        done
                        test "$HEALTH" = "healthy" || {
                            echo "FAILED: $CONTAINER did not become healthy (status: $HEALTH)"
                            podman logs --tail 80 "$CONTAINER"
                            exit 1
                        }
                        echo "$CONTAINER: healthy"
                    done

                    # 2. nginx is up.
                    curl -fsS -o /dev/null http://127.0.0.1:8080/healthz

                    # 3. The backend URL is NOT publicly reachable (must not be 200).
                    if curl -fsS -o /dev/null --max-time 3 http://127.0.0.1:8000/api/health; then
                        echo "WARNING: backend port 8000 is published on this host"
                    fi

                    # 4. End-to-end: nginx -> backend, and the API answers without a session.
                    #    401 (not 502/504) proves the proxy and the DNS resolver work.
                    STATUS=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/api/auth/me)
                    test "$STATUS" = "401" || {
                        echo "FAILED: /api/auth/me through nginx returned $STATUS, expected 401"
                        podman logs --tail 80 "$FRONTEND_CONTAINER"
                        exit 1
                    }
                    echo "PASSED: nginx -> backend proxy returns 401 as expected"
                '''
            }
        }
    }

    post {
        failure {
            sh '''
                podman logs --tail 80 "$BACKEND_CONTAINER"  || true
                podman logs --tail 80 "$FRONTEND_CONTAINER" || true
            '''
        }
        always {
            sh 'podman logout docker.io || true'
        }
    }
}
