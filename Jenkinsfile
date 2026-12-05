pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timestamps()
        timeout(time: 30, unit: 'MINUTES')
    }

    // The first build enables automatic polling of GitHub every ~2 minutes.
    triggers {
        pollSCM('H/2 * * * *')
    }

    environment {
        IMAGE_NAME = 'flask-cicd'
        APP_CONTAINER = 'flask-cicd-app'
        APP_NETWORK = 'flask-cicd-network'
        APP_VOLUME = 'flask-cicd-data'
    }

    stages {
        stage('1 - Checkout GitHub') {
            steps {
                deleteDir()
                script {
                    def revision = checkout scm
                    env.GIT_SHORT = revision.GIT_COMMIT.take(8)
                }
            }
        }

        stage('2 - Install dependencies') {
            steps {
                sh '''
                    python3 -m venv .venv
                    .venv/bin/python -m pip install -r requirements-dev.txt
                '''
            }
        }

        stage('3 - Run Pytest') {
            steps {
                sh '''
                    mkdir -p reports
                    .venv/bin/python -m pytest -v --junitxml=reports/pytest.xml
                '''
            }
            post {
                always {
                    junit testResults: 'reports/pytest.xml', allowEmptyResults: true
                }
            }
        }

        stage('4 - Build Docker image') {
            steps {
                script {
                    withCredentials([usernamePassword(credentialsId: 'dockerhub-credentials',
                        usernameVariable: 'DH_USER', passwordVariable: 'DH_TOKEN')]) {
                        env.IMAGE_REF = "${env.DH_USER}/${env.IMAGE_NAME}:build-${env.BUILD_NUMBER}-${env.GIT_SHORT}"
                    }
                }
                sh 'docker build --tag "$IMAGE_REF" .'
            }
        }

        stage('5 - Push to Docker Hub') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-credentials',
                    usernameVariable: 'DH_USER', passwordVariable: 'DH_TOKEN')]) {
                    sh '''
                        set +x
                        export DOCKER_CONFIG=$(mktemp -d)
                        trap 'rm -rf "$DOCKER_CONFIG"' EXIT
                        printf '%s' "$DH_TOKEN" | docker login --username "$DH_USER" --password-stdin
                        docker push "$IMAGE_REF"
                    '''
                }
            }
        }

        stage('6 - Pull from Docker Hub') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-credentials',
                    usernameVariable: 'DH_USER', passwordVariable: 'DH_TOKEN')]) {
                    sh '''
                        set +x
                        export DOCKER_CONFIG=$(mktemp -d)
                        trap 'rm -rf "$DOCKER_CONFIG"' EXIT
                        printf '%s' "$DH_TOKEN" | docker login --username "$DH_USER" --password-stdin
                        docker image rm "$IMAGE_REF"
                        docker pull "$IMAGE_REF"
                        docker image inspect --format='{{json .RepoDigests}}' "$IMAGE_REF"
                    '''
                }
            }
        }

        stage('7 - Deploy container') {
            steps {
                sh '''
                    docker network inspect "$APP_NETWORK" > /dev/null
                    docker volume create "$APP_VOLUME"
                    if docker container inspect "$APP_CONTAINER" > /dev/null 2>&1; then
                        docker rm -f "$APP_CONTAINER"
                    fi
                    docker run -d --name "$APP_CONTAINER" \
                        --network "$APP_NETWORK" \
                        --publish 127.0.0.1:5000:5000 \
                        --mount "type=volume,source=$APP_VOLUME,target=/data" \
                        --restart unless-stopped \
                        "$IMAGE_REF"
                '''
            }
        }

        stage('8 - Verify application') {
            steps {
                sh '''
                    for attempt in $(seq 1 30); do
                        if curl -fsS --max-time 3 "http://$APP_CONTAINER:5000/health" \
                            | python3 -c 'import sys,json; sys.exit(0 if json.load(sys.stdin).get("status") == "ok" else 1)' \
                            && curl -fsS --max-time 3 -o /dev/null "http://$APP_CONTAINER:5000/"; then
                            echo "SUCCESS: health endpoint and home page are operational."
                            exit 0
                        fi
                        sleep 2
                    done
                    docker logs --tail 100 "$APP_CONTAINER" || true
                    echo "ERROR: application verification failed."
                    exit 1
                '''
            }
        }
    }

    post {
        success {
            echo "CI/CD successful. Image: ${env.IMAGE_REF} | http://localhost:5000"
        }
        failure {
            echo 'Pipeline failed. Inspect the failed stage and its logs.'
        }
    }
}
