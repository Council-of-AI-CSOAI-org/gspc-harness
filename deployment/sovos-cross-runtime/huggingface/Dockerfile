FROM registry.access.redhat.com/ubi9/python-312@sha256:fe8ca882d4a0168b1761ce4baaccd85c800eaffef63f9a130d0d4a74ea26424a
WORKDIR /opt/app-root/src
COPY --chown=1001:0 rooted_capsule.py document_lineage_gate.py receipt.json app.py variation.py ./
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 1001
EXPOSE 7860
CMD ["python3","app.py"]
