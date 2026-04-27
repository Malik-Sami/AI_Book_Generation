import json
from openai import OpenAI
from dotenv import load_dotenv
import os
import requests


load_dotenv()  

client = OpenAI()

form_file_path = "form.json"

def read_form_data():
    try:
        with open(form_file_path, 'r') as f:
            json_data = json.load(f)

        # Convert the JSON object back to a formatted string for the model
        json_string = json.dumps(json_data, indent=2)
        print("Successfully read JSON content.")
        print(json_string)

    except FileNotFoundError:
        print(f"Error: The file '{form_file_path}' was not found.")
        exit()
    except json.JSONDecodeError:
        print(f"Error: The file '{form_file_path}' is not a valid JSON file.")
        exit()

    return json_string

def create_outline_of_chapters(json_string: str):
    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "user",
                    "content": json_string
                },
                {
                    "role": "system",
                    "content": "You are an expert content planner and JSON data generator. Your task is to generate a JSON object that strictly adheres to the schema provided by the user. You must not include any commentary, explanations, or text outside of the final, valid JSON object. The output must be a single, complete JSON object. The top-level keys are 'title', 'target_pages', 'type'  'trim', 'paper_color', 'image_style', 'keywords' and 'chapters', . The 'chapters' array must contain objects with 'title', 'pages', and 'notes' fields."
                }
            ]
        )
        generated_data = response.choices[0].message.content
        generated_data = generated_data.lstrip('```json')
        generated_data = generated_data.rstrip('```')
        print("\n---GENERATED DATA---")
        print(generated_data)

        return generated_data

    except Exception as e:
        print(f"\nAn error occurred during the API call: {e}")

def create_recipe_book(generated_outline: str):
    try:
        response2 = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "user",
                    "content": generated_outline
                },
                {
                    "role": "system",
                    "content": "You are an expert writer and a JSON data generator. Your task is to generate chapters that strictly adheres to the schema provided by the user. You must not include any commentary, explanations, or text outside of the final, valid JSON object. The output must be a single, complete JSON object. The top-level keys are 'chapter_number', 'chapter_title', 'chapter_content'. Generate detailed content for each chapter based on the provided outline."
                }
            ]
        )
        generated_chapters = response2.choices[0].message.content
        print("\n---GENERATED CHAPTERS---")
        generated_chapters = generated_chapters.lstrip('```json')
        generated_chapters = generated_chapters.rstrip('```')
        return generated_chapters

    except Exception as e:
        print(f"\nAn error occurred during the API call: {e}")


def generate_dalle_prompt_with_gpt(chapter_title, chapter_content, image_style):
    try:
        system_prompt = (
            "You are an expert AI prompt engineer who creates versatile visual prompts for various products "
            "like coloring books, journals, and high-end photography. Your task is to convert a chapter's title "
            "and content into a single, highly descriptive DALL-E prompt. "
            "The prompt MUST summarize the main theme/objects of the content and incorporate the following aesthetic style: "
            f"'{image_style}'. The final image must be a visual representation of the key concepts from the text."
        )

        user_prompt = (
            f"Chapter Title: '{chapter_title}'.\n"
            f"Chapter Content: '{chapter_content}'.\n\n"
            "Generate one single, detailed DALL-E prompt that uses the provided content and style:"
        )

        print(f"-> Generating prompt for: {chapter_title}...")

        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Cost-effective model for this task
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.7,
            max_tokens=150
        )

        # Clean up the generated text (remove quotes, etc.)
        generated_prompt = response.choices[0].message.content.strip().replace('"', '')
        return generated_prompt

    except Exception as e:
        print(f"An error occurred during GPT prompt generation: {e}")
        return None


def generate_dalle_image(prompt):
    try:
        print(f"-> Generating DALL-E image...")

        response = client.images.generate(
            model="dall-e-3",
            prompt=prompt,
            size="1024x1792",
            quality="standard",
            n=1
        )

        image_url = response.data[0].url
        return image_url

    except Exception as e:
        print(f"An error occurred during DALL-E image generation: {e}")
        return None


def download_and_save_image(image_url, chapter_number, chapter_title, save_dir="generated_images"):
    if not image_url:
        print("Skipping download: Image URL is missing.")
        return

    # Create the directory if it doesn't exist
    os.makedirs(save_dir, exist_ok=True)

    # Create a safe filename
    safe_title = "".join(c if c.isalnum() or c in (' ', '_') else '_' for c in chapter_title).strip().replace(' ', '_')
    filename = f"chapter_{chapter_number}_{safe_title}.png"
    save_path = os.path.join(save_dir, filename)

    print(f"-> Downloading and saving image to: {save_path}...")

    try:
        # Use requests to download the image data
        response = requests.get(image_url)
        response.raise_for_status()  # Raise an exception for bad status codes (4xx or 5xx)

        # Save the binary content
        with open(save_path, 'wb') as f:
            f.write(response.content)

        print(f"✅ Successfully saved image: {filename}")
        return save_path

    except requests.exceptions.RequestException as e:
        print(f"An error occurred during image download: {e}")
        return None

def main_image_creation_pipeline(chapters, image_style):
    # List to store final image file paths
    generated_images_data = []
    for chapter in chapters:
        chapter_num = chapter["chapter_number"]
        title = chapter["chapter_title"]
        content = chapter["chapter_content"]

        print("\n" + "=" * 70)
        print(f"STARTING CHAPTER {chapter_num}: {title}")
        print("=" * 70)

        # A. Use GPT to generate the DALL-E prompt
        dalle_prompt = generate_dalle_prompt_with_gpt(title, content, image_style)
        if dalle_prompt:
            print(f"\nGenerated Prompt:\n'{dalle_prompt}'")

            # B. Use DALL-E to generate the image URL
            image_url = generate_dalle_image(dalle_prompt)

            if image_url:
                print(f"Image URL: {image_url}")

                # C. Download and save the image
                saved_path = download_and_save_image(image_url, chapter_num, title)

                # Store results
                generated_images_data.append({
                    "chapter_number": chapter_num,
                    "prompt": dalle_prompt,
                    "image_url": image_url,
                    "saved_file": saved_path
                })

                print("-" * 70)

            print("\n\n--- PIPELINE COMPLETE ---")
            # Output the list of results
            print("Final List of Generated Images Data:")
            print(json.dumps(generated_images_data, indent=4))


def main():
    form_data = read_form_data()
    outline = create_outline_of_chapters(form_data)
    outline_data_dict = json.loads(outline)
    image_style = outline_data_dict['image_style']
    chapters = create_recipe_book(outline)
    chapters_data_dict = json.loads(chapters)
    print(chapters_data_dict)
    main_image_creation_pipeline(chapters_data_dict, image_style)


if __name__ == "__main__":
    main()
