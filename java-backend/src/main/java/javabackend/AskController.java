package javabackend;

import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

@RestController
@CrossOrigin(origins = "*")
public class AskController {

    private static final String PYTHON_API_URL = "http://127.0.0.1:8000/ask";

    @GetMapping("/ping")
    public String ping() {
        return "Spring Boot 正常运行";
    }

    @PostMapping(
            value = "/ask",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<String> ask(@RequestBody QuestionRequest request) {
        String question = request.getQuestion();

        if (question == null || question.trim().isEmpty()) {
            return ResponseEntity.badRequest()
                    .contentType(MediaType.APPLICATION_JSON)
                    .body("{\"error\":\"问题不能为空\"}");
        }

        HttpURLConnection connection = null;

        try {
            URL url = new URL(PYTHON_API_URL);
            connection = (HttpURLConnection) url.openConnection();

            connection.setRequestMethod("POST");
            connection.setConnectTimeout(10000);
            connection.setReadTimeout(60000);
            connection.setRequestProperty(
                    "Content-Type",
                    "application/json; charset=UTF-8"
            );
            connection.setDoOutput(true);

            String pythonRequestJson = buildPythonRequestJson(request);

            try (OutputStream outputStream = connection.getOutputStream()) {
                outputStream.write(
                        pythonRequestJson.getBytes(StandardCharsets.UTF_8)
                );
            }

            int statusCode = connection.getResponseCode();

            InputStream inputStream = statusCode >= 200 && statusCode < 300
                    ? connection.getInputStream()
                    : connection.getErrorStream();

            String pythonResponse = readText(inputStream);

            return ResponseEntity.status(statusCode)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(pythonResponse);

        } catch (Exception e) {
            return ResponseEntity.internalServerError()
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(
                            "{\"error\":\"Java 调用 Python 服务失败\",\"message\":\""
                                    + escapeJson(e.getMessage())
                                    + "\"}"
                    );
        } finally {
            if (connection != null) {
                connection.disconnect();
            }
        }
    }

    private String buildPythonRequestJson(QuestionRequest request) {
        StringBuilder json = new StringBuilder();

        json.append("{");
        json.append("\"question\":\"")
                .append(escapeJson(request.getQuestion()))
                .append("\"");

        if (request.getTop_k() != null) {
            int topK = request.getTop_k();

            if (topK < 1) {
                topK = 1;
            }

            if (topK > 12) {
                topK = 12;
            }

            json.append(",\"top_k\":")
                    .append(topK);
        }

        json.append("}");

        return json.toString();
    }

    private String readText(InputStream inputStream) throws Exception {
        if (inputStream == null) {
            return "";
        }

        StringBuilder result = new StringBuilder();

        try (
                BufferedReader reader = new BufferedReader(
                        new InputStreamReader(
                                inputStream,
                                StandardCharsets.UTF_8
                        )
                )
        ) {
            String line;

            while ((line = reader.readLine()) != null) {
                result.append(line);
            }
        }

        return result.toString();
    }

    private String escapeJson(String text) {
        if (text == null) {
            return "";
        }

        return text
                .replace("\\", "\\\\")
                .replace("\"", "\\\"")
                .replace("\n", "\\n")
                .replace("\r", "\\r");
    }

    public static class QuestionRequest {
        private String question;
        private Integer top_k;

        public String getQuestion() {
            return question;
        }

        public void setQuestion(String question) {
            this.question = question;
        }

        public Integer getTop_k() {
            return top_k;
        }

        public void setTop_k(Integer top_k) {
            this.top_k = top_k;
        }
    }
}