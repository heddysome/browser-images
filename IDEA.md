# Idea
All the images a user sees in a browser are stored automatically to a destination folder

# Details
- a script launches Chrome browser
- script periodically checks images and videos on the webpage and adds img and video urls to a queue for future download 
- all names of successfully downloaded images are stored into ./db/processed.txt - and script reads it on start
-  If images already have been processed - they will be not added to the queue
- another process checks if the queue has any image links, if so script downloads them to a destination folder
- for each domain there will be separated procedure to change image url (or generate another url) with bigger image. for exaple the user sees a catalog page with small images and there are bigger image can be found if the user clicks the link
- if current website (domain) is not availabe for downloading a bigger version of an image then the current version must be downloaded
- Ctrl-C to exit the script


# settings in the beginning of the file
- destination folder for images
- path to Chrome profile directory
- how often script plays sound (short beep) to let the user the images are being processed. Default is every 10 images
- timeout for image download
- how oftern to check the page for new images (default is 0.5 sec)

# Stack
- Python3.13
- SeleniumBase
- Requests

# Architecture
- chrome_images.py - main script
- domains.py - a secondary script which will have logic to modify image url to get a bigger image