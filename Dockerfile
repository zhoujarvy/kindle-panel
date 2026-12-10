# 使用 NAS 上已缓存的镜像,避免依赖外部加速源
FROM python:3.12-alpine

ENV TZ=Asia/Shanghai \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 依赖统一由 requirements.txt 管理;镜像自带一份代码,便于不挂载卷直接运行
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY . /app

# 中文字体由 compose 把宿主机 /usr/share/fonts 只读挂进来
# 常用部署是 compose 的 .:/app 卷挂载,改文件后 docker restart 即可生效
CMD ["python", "app.py"]
