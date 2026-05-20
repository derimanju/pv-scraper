# Use Playwright's official python image which has all required browser dependencies
FROM mcr.microsoft.com/playwright/python:v1.44.0-jammy

WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Playwright browsers are already installed in the base image, 
# but if you need to ensure specific browsers:
# RUN playwright install chromium

# Copy all project files into the container
COPY . .

# Environment variables
ENV PYTHONUNBUFFERED=1
ENV PORT=8080

# Expose port (Cloud Run sets the PORT env var, typically 8080)
EXPOSE 8080

# Command to run the Cloud Run server
CMD ["python", "cloud_run.py"]
