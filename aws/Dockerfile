FROM public.ecr.aws/lambda/python:3.12
RUN dnf install -y libgomp && dnf clean all
COPY backend/requirements*.txt /tmp/requirements/
RUN pip install --no-cache-dir -r /tmp/requirements/requirements.txt --target ${LAMBDA_TASK_ROOT}
COPY backend ${LAMBDA_TASK_ROOT}/backend
COPY ml ${LAMBDA_TASK_ROOT}/ml
COPY aws ${LAMBDA_TASK_ROOT}/aws
CMD ["aws.worker.handler"]
