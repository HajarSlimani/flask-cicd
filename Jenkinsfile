pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timestamps()
        timeout(time: 30, unit: 'MINUTES')
    }

    triggers {
        pollSCM('H/2 * * * *')
    }

    environment {
        IMAGE_NAME = 'flask-cicd'
        APP_CONTAINER = 'flask-cicd-app'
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
                powershell '''
                    $ErrorActionPreference = 'Stop'
                    python --version
                    if ($LASTEXITCODE -ne 0) { throw 'Python is not available to Jenkins.' }
                    python -m venv .venv
                    if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed.' }
                    & ./.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
                    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
                '''
            }
        }

        stage('3 - Run Pytest') {
            steps {
                powershell '''
                    $ErrorActionPreference = 'Stop'
                    New-Item -ItemType Directory -Path reports -Force | Out-Null
                    & ./.venv/Scripts/python.exe -m pytest -v --junitxml=reports/pytest.xml
                    if ($LASTEXITCODE -ne 0) { throw 'Pytest failed.' }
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
                powershell '''
                    $ErrorActionPreference = 'Stop'
                    docker version
                    if ($LASTEXITCODE -ne 0) { throw 'Docker engine is not available to Jenkins.' }
                    docker build --tag $env:IMAGE_REF .
                    if ($LASTEXITCODE -ne 0) { throw 'Docker build failed.' }
                '''
            }
        }

        stage('5 - Push to Docker Hub') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-credentials',
                    usernameVariable: 'DH_USER', passwordVariable: 'DH_TOKEN')]) {
                    powershell '''
                        $ErrorActionPreference = 'Stop'
                        # Python forwards the token directly to Docker stdin.
                        $loginScript = @'
import os
import subprocess
import sys

user = os.environ.get("DH_USER", "").strip()
token = os.environ.get("DH_TOKEN", "").strip()
if not user or not token:
    sys.exit("Docker Hub credentials are missing.")
print("Docker Hub credentials loaded; values are not displayed.", flush=True)
result = subprocess.run(
    ["docker.exe", "login", "--username", user, "--password-stdin"],
    input=token.encode("utf-8")
)
sys.exit(result.returncode)
'@
                        $loginScript | & ./.venv/Scripts/python.exe -
                        if ($LASTEXITCODE -ne 0) { throw 'Docker Hub login failed.' }
                        try {
                            docker push $env:IMAGE_REF
                            if ($LASTEXITCODE -ne 0) { throw 'Docker push failed.' }
                        } finally {
                            docker logout | Out-Null
                        }
                    '''
                }
            }
        }

        stage('6 - Pull from Docker Hub') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-credentials',
                    usernameVariable: 'DH_USER', passwordVariable: 'DH_TOKEN')]) {
                    powershell '''
                        $ErrorActionPreference = 'Stop'
                        # Python forwards the token directly to Docker stdin.
                        $loginScript = @'
import os
import subprocess
import sys

user = os.environ.get("DH_USER", "").strip()
token = os.environ.get("DH_TOKEN", "").strip()
if not user or not token:
    sys.exit("Docker Hub credentials are missing.")
print("Docker Hub credentials loaded; values are not displayed.", flush=True)
result = subprocess.run(
    ["docker.exe", "login", "--username", user, "--password-stdin"],
    input=token.encode("utf-8")
)
sys.exit(result.returncode)
'@
                        $loginScript | & ./.venv/Scripts/python.exe -
                        if ($LASTEXITCODE -ne 0) { throw 'Docker Hub login failed.' }
                        try {
                            docker image rm $env:IMAGE_REF
                            if ($LASTEXITCODE -ne 0) { throw 'Local image removal failed.' }
                            docker pull $env:IMAGE_REF
                            if ($LASTEXITCODE -ne 0) { throw 'Docker pull failed.' }
                            docker image inspect --format '{{json .RepoDigests}}' $env:IMAGE_REF
                            if ($LASTEXITCODE -ne 0) { throw 'Docker image inspection failed.' }
                        } finally {
                            docker logout | Out-Null
                        }
                    '''
                }
            }
        }

        stage('7 - Deploy container') {
            steps {
                powershell '''
                    $ErrorActionPreference = 'Stop'
                    docker volume create $env:APP_VOLUME
                    if ($LASTEXITCODE -ne 0) { throw 'Docker volume creation failed.' }
                    $containers = docker container ls -a --format '{{.Names}}'
                    if ($LASTEXITCODE -ne 0) { throw 'Docker container listing failed.' }
                    if ($containers -contains $env:APP_CONTAINER) {
                        docker rm -f $env:APP_CONTAINER
                        if ($LASTEXITCODE -ne 0) { throw 'Old container removal failed.' }
                    }
                    docker run -d --name $env:APP_CONTAINER --publish 127.0.0.1:5000:5000 --mount "type=volume,source=$env:APP_VOLUME,target=/data" --restart unless-stopped $env:IMAGE_REF
                    if ($LASTEXITCODE -ne 0) { throw 'Docker deployment failed.' }
                '''
            }
        }

        stage('8 - Verify application') {
            steps {
                powershell '''
                    $ErrorActionPreference = 'Stop'
                    $verifyScript = @'
import json
import time
import urllib.request

base_url = "http://127.0.0.1:5000"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

for attempt in range(1, 31):
    try:
        with opener.open(base_url + "/health", timeout=3) as response:
            health_code = response.status
            health_data = json.load(response)
        with opener.open(base_url + "/", timeout=3) as response:
            home_code = response.status

        if health_code == 200 and isinstance(health_data, dict) and health_data.get("status") == "ok" and home_code == 200:
            print("SUCCESS: /health HTTP 200, status=ok; / HTTP 200.", flush=True)
            break

        print(f"Attempt {attempt}/30: health={health_code}, body={health_data!r}, home={home_code}", flush=True)
    except (OSError, ValueError) as error:
        print(f"Attempt {attempt}/30: {error}", flush=True)

    if attempt < 30:
        time.sleep(2)
else:
    print("Application verification failed after 30 attempts.", flush=True)
    raise SystemExit(1)
'@
                    $verifyScript | & ./.venv/Scripts/python.exe -
                    if ($LASTEXITCODE -ne 0) {
                        throw 'Application verification failed. See the diagnostic messages above.'
                    }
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
