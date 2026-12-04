-- ============================================================================
-- INTERVIEWIQ - MySQL 8.0+ Database Schema
-- AI-Powered Interview Preparation System
-- Tables: Users, Resumes, Resume Details, Interviews, Questions, Answers,
--         Interview Results, Skill Metrics, and Study Milestones
-- ============================================================================

CREATE DATABASE IF NOT EXISTS interviewiq
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE interviewiq;

-- ----------------------------------------------------------------------------
-- 1. Users & Student Profiles
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(255) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  target_role VARCHAR(120) NOT NULL DEFAULT 'Software Engineer',
  experience_level VARCHAR(80) NOT NULL DEFAULT 'Student / New Grad',
  university VARCHAR(160) NOT NULL DEFAULT '',
  readiness_score TINYINT UNSIGNED NOT NULL DEFAULT 72,
  streak_days SMALLINT UNSIGNED NOT NULL DEFAULT 1,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_email (email),
  INDEX idx_users_role (target_role)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 2. Uploaded Resumes
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS resumes (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  original_filename VARCHAR(255) NOT NULL,
  stored_filename VARCHAR(255) NOT NULL,
  mime_type VARCHAR(120) NOT NULL,
  file_size_bytes INT UNSIGNED NOT NULL DEFAULT 0,
  extracted_text LONGTEXT NULL,
  target_role VARCHAR(120) NOT NULL DEFAULT 'Software Engineer',
  job_description TEXT NULL,
  ats_score TINYINT UNSIGNED NULL,
  parsed_skills_json JSON NULL,
  analysis_json JSON NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_resumes_stored_filename (stored_filename),
  INDEX idx_resumes_user_created (user_id, created_at DESC),
  CONSTRAINT fk_resumes_user
    FOREIGN KEY (user_id) REFERENCES users (id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 3. Resume Details (Structured Extracted Fields & ATS Breakdown)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS resume_details (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  resume_id BIGINT UNSIGNED NOT NULL,
  user_id BIGINT UNSIGNED NOT NULL,
  candidate_name VARCHAR(120) NOT NULL DEFAULT '',
  candidate_email VARCHAR(255) NOT NULL DEFAULT '',
  phone VARCHAR(40) NOT NULL DEFAULT '',
  summary_text TEXT NULL,
  education_json JSON NULL,
  experience_json JSON NULL,
  projects_json JSON NULL,
  skills_json JSON NULL,
  certifications_json JSON NULL,
  ats_score TINYINT UNSIGNED NULL,
  matched_keywords_json JSON NULL,
  missing_keywords_json JSON NULL,
  improvement_suggestions_json JSON NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_resume_details_resume (resume_id),
  INDEX idx_resume_details_user (user_id, created_at DESC),
  CONSTRAINT fk_resume_details_resume
    FOREIGN KEY (resume_id) REFERENCES resumes (id)
    ON DELETE CASCADE,
  CONSTRAINT fk_resume_details_user
    FOREIGN KEY (user_id) REFERENCES users (id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 4. Interviews (AI & Quick-Practice Interview Sessions)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS interview_sessions (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  resume_id BIGINT UNSIGNED NULL,
  title VARCHAR(180) NOT NULL,
  category VARCHAR(80) NOT NULL DEFAULT 'DSA Coding',
  interview_type ENUM('technical', 'behavioral', 'system_design', 'resume_based', 'mixed')
    NOT NULL DEFAULT 'technical',
  difficulty VARCHAR(40) NOT NULL DEFAULT 'Medium',
  status ENUM('in_progress', 'completed', 'abandoned')
    NOT NULL DEFAULT 'in_progress',
  total_questions TINYINT UNSIGNED NOT NULL DEFAULT 5,
  duration_mins SMALLINT UNSIGNED NOT NULL DEFAULT 30,
  overall_score DECIMAL(5,2) NULL,
  summary_json JSON NULL,
  started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  completed_at DATETIME NULL,
  PRIMARY KEY (id),
  INDEX idx_sessions_user_status_started (user_id, status, started_at DESC),
  INDEX idx_sessions_resume (resume_id),
  CONSTRAINT fk_sessions_user
    FOREIGN KEY (user_id) REFERENCES users (id)
    ON DELETE CASCADE,
  CONSTRAINT fk_sessions_resume
    FOREIGN KEY (resume_id) REFERENCES resumes (id)
    ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 5. Questions (Generated Interview Questions)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS interview_questions (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  session_id BIGINT UNSIGNED NOT NULL,
  question_order SMALLINT UNSIGNED NOT NULL,
  topic VARCHAR(120) NOT NULL DEFAULT 'General',
  difficulty VARCHAR(40) NOT NULL DEFAULT 'Medium',
  question_text TEXT NOT NULL,
  expected_rubric_json JSON NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_questions_session_order (session_id, question_order),
  CONSTRAINT fk_questions_session
    FOREIGN KEY (session_id) REFERENCES interview_sessions (id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 6. Answers (Candidate Answers & Gemini AI Evaluations)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS interview_answers (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  question_id BIGINT UNSIGNED NOT NULL,
  answer_text LONGTEXT NOT NULL,
  time_taken_sec INT UNSIGNED NOT NULL DEFAULT 0,
  score DECIMAL(5,2) NULL,
  subscores_json JSON NULL,
  strengths_json JSON NULL,
  improvements_json JSON NULL,
  ideal_answer TEXT NULL,
  ai_feedback TEXT NULL,
  evaluated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_answers_question (question_id),
  CONSTRAINT fk_answers_question
    FOREIGN KEY (question_id) REFERENCES interview_questions (id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 7. Interview Results (Final Session Scorecards & Recommendations)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS interview_results (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  session_id BIGINT UNSIGNED NOT NULL,
  user_id BIGINT UNSIGNED NOT NULL,
  overall_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  technical_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  communication_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  problem_solving_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  confidence_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  verdict VARCHAR(60) NOT NULL DEFAULT 'Needs Practice',
  strengths_json JSON NULL,
  weaknesses_json JSON NULL,
  recommendations_json JSON NULL,
  summary_text TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_results_session (session_id),
  INDEX idx_results_user_created (user_id, created_at DESC),
  CONSTRAINT fk_results_session
    FOREIGN KEY (session_id) REFERENCES interview_sessions (id)
    ON DELETE CASCADE,
  CONSTRAINT fk_results_user
    FOREIGN KEY (user_id) REFERENCES users (id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 8. Aggregated User Skill Competency Metrics
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS skill_metrics (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  skill_name VARCHAR(100) NOT NULL,
  category VARCHAR(80) NOT NULL DEFAULT 'Technical',
  avg_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  attempts_count INT UNSIGNED NOT NULL DEFAULT 0,
  last_practiced_at DATETIME NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_skill_metrics_user_skill (user_id, skill_name),
  INDEX idx_skill_metrics_user_score (user_id, avg_score),
  CONSTRAINT fk_skill_metrics_user
    FOREIGN KEY (user_id) REFERENCES users (id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 9. Student Study Milestones & Checklist Goals
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS study_milestones (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NOT NULL,
  title VARCHAR(200) NOT NULL,
  track VARCHAR(80) NOT NULL DEFAULT 'General',
  due_label VARCHAR(80) NOT NULL DEFAULT 'This week',
  due_date DATE NULL,
  is_completed TINYINT(1) NOT NULL DEFAULT 0,
  completed_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  INDEX idx_milestones_user_completed (user_id, is_completed, id),
  CONSTRAINT fk_milestones_user
    FOREIGN KEY (user_id) REFERENCES users (id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
