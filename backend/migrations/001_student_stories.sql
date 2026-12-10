CREATE TABLE IF NOT EXISTS student_stories (
    source_file VARCHAR(255) NOT NULL REFERENCES files(file_name) ON DELETE CASCADE,
    story_id VARCHAR(64) NOT NULL,
    student_name TEXT NOT NULL CHECK (length(trim(student_name)) > 0),
    story_date DATE NOT NULL,
    department TEXT NOT NULL CHECK (length(trim(department)) > 0),
    quote TEXT NOT NULL CHECK (length(trim(quote)) > 0),
    PRIMARY KEY (source_file, story_id)
);
