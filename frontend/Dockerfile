# SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
# Multi-stage build: compile the React app with Node, then serve it with Nginx on port 80.
FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
ENV BACKEND_URL=http://student-survey-backend:8000
ENV AGENT_URL=http://student-survey-agent:8001
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80