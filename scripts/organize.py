import os

def list_data_categories(base_path):
    """Lists the main data categories in the framework."""
    print("Data Categories:")
    categories = ['personal', 'professional', 'academic', 'legal', 'clinical', 'technical']
    for category in categories:
        path = os.path.join(base_path, category)
        if os.path.isdir(path):
            print(f"- {category}")

if __name__ == "__main__":
    # The script assumes it's in the 'scripts' directory, so we go one level up.
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    list_data_categories(project_root)
