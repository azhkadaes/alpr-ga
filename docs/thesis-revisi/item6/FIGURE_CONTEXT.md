## Figure 4.1 Hugging Face dataset acquisition and split verification

Surrounding thesis text:
Data collection plans three sources of data: the vehicle image archive for training, a collection of test videos with a ground-truth CSV for testing the system, and a list of registered plates for the whitelist. For each source, the results state what was collected, where it came from, how large it is, and what conditions it shows.

The vehicle image archive is stored on Hugging Face and was gathered from the COCO dataset together with the OIKN vehicle image dataset, which was collected from CCTV cameras across IKN. In total, it contains 19,784 pairs of an image and its label file, across four classes: cars (mobil), motorcycles (motor), trucks (truk), and buses (bis). Figure 4.1 shows the integrated dataset acquisition script, which pins the Hugging Face revision, verifies the number of images and labels in each prepared split, and writes the four-class dataset configuration. The checkpoint register records 34,517 source archive images: 13,921 cars, 16,631 motorcycles, 1,730 trucks, and 2,235 buses, before preprocessing.

[IMG]

## Figure 4.5 Letterboxing, image cleaning and automatic YOLO annotation

Surrounding thesis text:
(a) Letterboxing

[IMG](b) Image cleaning and duplicate removal

[IMG]

(c) Automatic annotation and YOLO labels

## Figure 4.6 CCTV augmentation preset in the training launcher

Surrounding thesis text:
To check the result of resizing, the stored images were sampled after the dataset was split. Within each split, images were sorted by file name and 20 images were taken from each set at a fixed step: every 791st image of the 15,826 training images, every 148th image of the 2,966 validation images, and every 49th image of the 992 test images. All 60 of them measured 960 × 960 pixels, while the selected training run used an input size of 640 pixels, which was saved separately in its settings. During training, augmentation then changed the images slightly each time the model saw them. Figure 4.6 shows the augmentation settings in the training program, and Figure 4.7 shows a group of training images saved by the selected run.

The augmentation settings changed the color of the images through their hue, saturation, and brightness, by up to 0.015, 0.65, and 0.45, respectively. They also rotated the images by up to 3°, shifted them by up to 0.08 of their size, scaled them by up to 0.45, and tilted their perspective very slightly, by 0.0002. In addition, half of the images were flipped from left to right, while none were flipped upside down. Mosaic, which combines four images into one, was always applied, and mixup and copy-paste, which blend two images or paste objects from one image into another, were each used for about 5% of the images.

[IMG]

## Figure 4.8 Stratified split assignments and four-class dataset configuration

Surrounding thesis text:
[IMG]

## Figure 4.9 YOLO training launcher

Surrounding thesis text:
Three models were prepared and put together: the YOLOv11 vehicle detector trained in this study, the pretrained YOLOv11 plate detector, and the pretrained PaddleOCR. The results cover the training run, the order in which the models work together while the system runs, and the records that show where each model came from.

The vehicle detector was fine-tuned in the training run named yolo11m_dataset_archive-8. Figure 4.9 shows the training launcher, which holds the training settings in one configurable script. The checkpoint was produced by four successive runs, whose settings and logs are kept in the model archive.

[IMG]

## Figure 4.10 Model initialization, vehicle and plate detection, and PaddleOCR inference

Surrounding thesis text:
[IMG](b) Vehicle detection and batched plate detection

[IMG]

(c) Plate cropping and OCR inference

[IMG]

## Figure 4.11 Integrated detector validation and metric calculation

Surrounding thesis text:
[IMG]

## Figure 4.17 Admin whitelist route and passage persistence fields

Surrounding thesis text:
The application exposes endpoints through FastAPI, and presents the browser interface in React. Figure 4.17 shows the code that adds a plate to the whitelist and the fields saved for each passage, where each passage record links the recognition result to its timestamps, the producing model version, and its evidence. When a plate is added to the whitelist, the route also stores a normalized plate key, and it accepts changes from the Admin role only.

[IMG](a) Admin whitelist registration

[IMG](b) Passage persistence model

## Figure 4.18 Monitor interface and access-log query filters

Surrounding thesis text:
Figure 4.18 shows the code of the route behind the monitor page and the database query behind the filters of the access log. The other three figures are screenshots taken during the recorded bench run. Figure 4.19 shows the monitor page displaying a crossing that was accepted. Figure 4.20 shows the access log, which lists the outcomes of the three crossings, and Figure 4.21 shows the whitelist with one active and one inactive entry.

[IMG](a) Monitor endpoint

[IMG](b) Access-log query and filters

## Figure 4.22 Automated whitelist role authorization test

Surrounding thesis text:
The access application was checked with automated API tests against a test database rather than the production database. First, a normal passage test sent two vehicles through the API, and each became one passage record with its snapshot, confirmed plate and access decision. Then, another test sent the same passage, snapshot and plate twice. The API returned the original record, refused data that conflicted with it, and stored only one passage and one gate command. After that, role tests checked what each user role is allowed to do. Whitelist create, edit, and delete requests from a Security Officer received a 403 Forbidden response, while signed-in officers could still view passages and the whitelist. Finally, a monitor test confirmed that the monitor page receives the decided passage record together with its decision and the status of its gate command.

Figure 4.22 presents an example of the automated role authorization tests in the repository. The test submits whitelist creation, modification and deletion requests as a Security Officer and expects a 403 Forbidden response. Figure 4.23 shows the four tests described above run on 7 December 2026 against the separate test database, and all of them passed. The full set of 98 automated backend tests was run at the same time, and 97 passed, while one was skipped because it needs the GPU libraries of the ALPR worker.

[IMG]

## Figure 4.23 Automated API test run on the separate test database

Surrounding thesis text:
Figure 4.22 presents an example of the automated role authorization tests in the repository. The test submits whitelist creation, modification and deletion requests as a Security Officer and expects a 403 Forbidden response. Figure 4.23 shows the four tests described above run on 7 December 2026 against the separate test database, and all of them passed. The full set of 98 automated backend tests was run at the same time, and 97 passed, while one was skipped because it needs the GPU libraries of the ALPR worker.

[IMG]

[IMG]

## Figure 4.24 Worker configuration, tracking, OCR consensus and passage publication

Surrounding thesis text:
(f) Crop quality constants

[IMG](g) Candidate eligibility and distinct frames

[IMG](h) Consensus selection

[IMG](i) Passage and snapshot publication

## Figure 4.25 Confidence check, whitelist decision, and gate-command creation

Surrounding thesis text:
[IMG](i) Passage and snapshot publication

After a plate is confirmed, the API first compares its OCR confidence with the threshold of 0.70. The plate is then looked up in the whitelist, and a gate command is created only for an accepted passage within the configured command validity period (Figure 4.25). Figure 4.26 follows the first passage of the bench run through the ALPR worker, the API, the monitor page and the simulated gate controller.

[IMG]

## Figure 4.26 Saved crossing-to-controller trace of the accepted passage

Surrounding thesis text:
After a plate is confirmed, the API first compares its OCR confidence with the threshold of 0.70. The plate is then looked up in the whitelist, and a gate command is created only for an accepted passage within the configured command validity period (Figure 4.25). Figure 4.26 follows the first passage of the bench run through the ALPR worker, the API, the monitor page and the simulated gate controller.

[IMG]

[IMG]

## Figure 4.27 Monitor page display acknowledgement and scoring criteria

Surrounding thesis text:
[IMG](a) Frontend display acknowledgement

[IMG](b) Backend display timestamp

[IMG](c) Ground-truth matching

[IMG](d) Evaluation metrics and acceptance criteria

## Figure 4.28 Recorded evaluation outcomes and latency checks

Surrounding thesis text:
[IMG](c) Ground-truth matching

[IMG](d) Evaluation metrics and acceptance criteria

[IMG]
