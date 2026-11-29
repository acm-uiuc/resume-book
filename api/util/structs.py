from typing import List, Literal, Optional, Annotated
from pydantic import BaseModel, ConfigDict, EmailStr, AnyUrl, Field, HttpUrl, StringConstraints
from .oai import LENGTH_LIMIT

TrimmedStr = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]

class DegreeListing(BaseModel):
    model_config = ConfigDict(extra="forbid")
    level: str
    yearStarted: int
    yearEnded: Optional[int] = None
    institution: str
    major: List[str] = Field(min_length=1)
    minor: List[str]
    gpa: float

class StudentProfileDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str
    name: str
    email: EmailStr
    linkedin: Optional[HttpUrl | Literal[""]] = None
    github: Optional[HttpUrl | Literal[""]] = None
    website: Optional[HttpUrl | Literal[""]] = None
    degrees: List[DegreeListing]
    bio: str
    skills: List[str]
    work_auth_required: bool
    sponsorship_required: bool
    resumePdfUrl: AnyUrl

class ResumeUploadPresignedRequest(BaseModel):
    file_size: int

class ProfileSearchRequest(BaseModel):
    degreeTypes: Optional[List[str]] = []
    gpa: Optional[float] = 3.0
    graduationYears: Optional[List[str]] = []
    majors: Optional[List[str]] = []
    semantic_query: Optional[TrimmedStr] = None

class GenerateProfileRequest(BaseModel):
    resumeText: str = Field(..., max_length=LENGTH_LIMIT)
    roleType: Literal["Internship"] | Literal['Full-Time'] | Literal['Research Assistant']
    roleKeywords: List[str]

class MassDownloadResumesRequest(BaseModel):
    usernames: List[str]

DEFAULT_USER_PROFILE = {
    "defaultResponse": True,
    "username": "someone@illinois.edu",
    "name": "John Doe",
    "email": "someone@illinois.edu",
    "linkedin": "",
    "github": "",
    "website": "",
    "degrees": [],
    "bio": "Student at the University of Illinois Urbana-Champaign seeking software engineering roles.",
    "skills": ["Python", "Java", "C++"],
    "work_auth_required": False,
    "sponsorship_required": False,
}


if __name__ == "__main__":
    degree = DegreeListing(
        level="BS",
        yearStarted=2015,
        yearEnded=2019,
        institution="University of Example",
        major=["Computer Science"],
        minor=["Mathematics"],
        gpa=3.9
    )

    student_profile = StudentProfileDetails(
        username="johndoe",
        name="John Doe",
        email="john.doe@example.com",
        linkedin=HttpUrl("https://www.linkedin.com/in/johndoe"),
        degrees=[degree],
        bio="A highly motivated student...",
        skills=["Python", "Data Analysis"],
        work_auth_required=True,
        sponsorship_required=False,
        resumePdfUrl=AnyUrl("https://example.com/resume.pdf")
    )

    print(student_profile)



def snake_to_camel(snake_str):
    components = snake_str.split('_')
    return components[0] + ''.join(x.title() for x in components[1:])

def convert_dict_keys_snake_to_camel(d):
    if isinstance(d, dict):
        new_dict = {}
        for k, v in d.items():
            new_key = snake_to_camel(k)
            new_dict[new_key] = convert_dict_keys_snake_to_camel(v) if isinstance(v, dict) else v
        return new_dict
    return d

