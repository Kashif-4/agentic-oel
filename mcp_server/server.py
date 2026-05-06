from mcp.server.fastmcp import FastMCP

# Create an MCP server named "PastPaperUtils"
mcp = FastMCP("PastPaperUtils")

@mcp.tool()
def calculate_grade(score: int, max_score: int) -> str:
    """
    Calculates the percentage and IGCSE-style grade based on score.
    """
    if max_score <= 0:
        return "Error: Max score must be greater than zero."
    
    percentage = (score / max_score) * 100
    
    if percentage >= 90:
        grade = "A*"
    elif percentage >= 80:
        grade = "A"
    elif percentage >= 70:
        grade = "B"
    elif percentage >= 60:
        grade = "C"
    elif percentage >= 50:
        grade = "D"
    elif percentage >= 40:
        grade = "E"
    else:
        grade = "U (Ungraded)"
        
    return f"Score: {score}/{max_score} | Percentage: {percentage:.1f}% | Grade: {grade}"

@mcp.tool()
def get_paper_lookup(subject_code: str) -> str:
    """
    Returns the subject name and details for a given CAIE subject code.
    """
    lookup = {
        "0625": "Physics (IGCSE)",
        "0610": "Biology (IGCSE)",
        "0620": "Chemistry (IGCSE)",
        "0580": "Mathematics (IGCSE)",
        "9702": "Physics (A-Level)",
        "9701": "Chemistry (A-Level)",
        "9700": "Biology (A-Level)"
    }
    
    subject = lookup.get(subject_code, "Unknown Subject")
    if subject == "Unknown Subject":
        return f"Subject code {subject_code} not found in database."
        
    return f"Subject: {subject} | Code: {subject_code}"

if __name__ == "__main__":
    mcp.run(transport='stdio')
