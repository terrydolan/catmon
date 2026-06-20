#!/usr/bin/python

"""Monitor the cat flap using a raspberry pi and peripherals.

    On cat entry, detected using reed switch connected to rpi GPIO:
        1. Take picture
        2. Classify picture as Boo, Simba or Unknown
        2. Upload picture to Google drive folder
        3. Tweet picture to Bluesky with classification

    Detect entry using magnet on cat flap door moving past reed switch connected to
    GPIO.

    Take picture using picamera module.

    Classify picture using catmonic.

    Upload pic to Google drive using pydrive wrapper to Google drive API.

    Tweet pic using atproto wrapper to Bluesky API.

    Private Google and Bluesky app authentication keys in config file.

    Runtime flags to control behaviour and test modes in config file.

    Uses logging module for key events.

    Author: Terry Dolan

    References (just some of the sources that have helped with the initial
    development, circa 2015):
    - GPIO interrupts: https://raspi.tv/2013/how-to-use-interrupts...
    - GPIO interference: https://www.raspberrypi.org/forums/viewtopic.php?t=53548
    - Gdrive: https://stackoverflow.com/questions/22555433/pydrive-and-google-drive
    -automate-verification-process
    # - Twitter: https://raspi.tv/2013/how-to-create-a-twitter-app-on-the-raspberry
    -pi-with-python-tweepy-part-1#app
    - Event logging: https://www.blog.pythonlibrary.org/2012/08/02/python-101-an
    -intro-to-logging/
    - Config files: https://www.blog.pythonlibrary.org/2013/10/25/python-101-an-intro
    -to-configparser/
    - Bluesky: https://atproto.blue/en/latest/

    catmon changes Aug-Oct 2023
    - primary aim: enhance catmon to include refactored catmonic-mobilenetv2 image
    classifier; requires port to raspberrypi 3b+ with 64-bit OS
    1. Use picamera2 instead of picamera, given picamera doesn't work on rpi 64-bit os
    2. Simplify camera config: set camera quality; do not set shutter_speed, vlip,
    brightness and contrast
    3. Create CatmonTestModeManager class to support testing of catmon (see
    catmon_test_mode_manager.py)
    4. Add CatmonTestModeManager.mode_no_gpio to allow testing without GPIO board
    5. Change image file name to include a test prefix if testing, so test images can
    be easily identified
    6. Add image classification using catmonic
    7. Change catmonic to allow change location of model, with default as ./models
    8. Change catmonic-app/catmonic_cli_app.py to use model in ../models
    9. Add CatmonTestModeManager.mode_sim_cam_image() to allow testing of classifier
    with simulated cat images
    10.Update to use Twitter v1 api to upload media and Twitter v2 api for sending
    tweets
    11. Update logging framework to create catmon_logger.py and import in all modules
    12. Add child logger for event handler
    13. Refactor catmon as a class to remove use of globals; split out additional
    methods to make more readable
    14. Send to gdrive folder based on classification
    15. Tune lighting and picamera2 params to get best results from camera and catmonic
    16. Use latest catmonic module with improved handling of model file

    catmon changes February 2025
    - primary aim: use enhanced image classifier: catmonic-landinglens
    1. Replace catmonic-mobilenet with catmonic-landinglens; replace local catmonic
    module in catmon root; test with catmonic-app/catmonic_cli_app.py
    2. Add catmonic-landinglens requirements to requirements.txt
    3. Test catmon on Windows; deploy to rpi and test; monitor and tune

    catmon changes 3rd June 2026
    - primary aim: catch tweepy.errors.HTTPException that is causing catmon crash on rpi
    - note: catmon fails with "402 Payment Required"; caused by Twitter introducing pay
    per transaction
    1. Modify reed_switch_event_handler() to catch error

    catmon changes 14th June 2026
    - primary aim: change catmon to tweet on BlueSky rather than Twitter
    1. Update catmon.ini to add a bluesky section with auth info
    2. Add new functions: setup_bluesky(), bsky_login, bsky_send_post_with_pil_image()
    3. Modify logic in __init__ and reed_switch_event_handler()
    4. Remove all Twitter / tweepy related code
    5. Add conditional import to add "/usr/lib/python3/dist-packages" to path if
    platform is raspberry pi (so that pycamera2 and RPi.GPIO) can be imported from
    system area (with their hardware libraries)
    6. Replace gdrive p12 key with JSON key in order to address credential package
    issue; required generation of new service key on Google Cloud dashboard (IAM &
    Admin | Service Accounts | Keys) and download to gdrive_keyfile.json
    7. Update catmon.ini svc_key_file to reference gdrive_keyfile.json
    8. Replace ServiceAccountCredentials.from_p12_keyfile with
    ServiceAccountCredentials.from_json_keyfile_name
    9. Suppress FutureWarnings for Google Auth (see To Do)
    10. Add docs folder with Markdown guidance files
    11. Refactor project-catmonic-landinglens as a package; add pyproject.toml and
    update catmon to add to requirements.txt and install package in venv:
    $pip install -e ../project-catmonic-landinglens
    12. Add mock items for raspberry pi's local system packages (GPIO, pycamera2,
    libcamera) to allow clean syntax checking and testing on Windows
    13. Add runtime section in catmon.ini and use to define catmon behaviour and
    testing; set default test mode for Windows
    14. Split requirements into: requirements-rpi-sys.txt and requirements.txt

    To Do:
    - Automatically place a very dark image in the auto_discard_images folder
    - Upgrade raspberry pi to latest OS, with improved handling of venv and system
    packages; see TODO_RPI.txt
    - Review requirements split if move to latest rpi OS, as plan is to create rpi venv
    with --system-site-packages, see docs: 'catmon upgrade from bullseye to
    bookworm*.md'
    - Replace pyDrive with latest google auth as current approach is deprecated;
    thereby removing httplib2 dependency
    - Introduce docker to allow port testing to rpi OS from windows, see docs:
    'catmon docker testing and deployment.md'

"""

###############################################################################
# Define code meta data
__author__ = "Terry Dolan"
__maintainer__ = "Terry Dolan"
__copyright__ = "Terry Dolan"
__license__ = "MIT"
__email__ = "terry8dolan@gmail.com"
__status__ = "Beta"
__version__ = "2.1.0"
__updated__ = "June 2026"

###############################################################################
# Import standard library, third-party and local modules

# Append python3/dist-packages to sys path if on the Raspberry pi as pycamera2 and
# GPIO are system packages, requiring native hardware support
import sys
import platform

from catmon_logger import logger

logger.info('started catmon set-up')

PI_HARDWARE = platform.machine() in ("armv7l", "aarch64")
if PI_HARDWARE:
    # add special settings related to rpi, TODO: review if rpi OS changes
    logger.info('detected rpi hardware, add system packages in rpi Bullseye')
    sys.path.append("/usr/lib/python3/dist-packages")
else:
    # add sepcial setting related to non-rpi hardware e.g. for windows
    logger.info('detected non rpi hardware, using mock versions of picamera() and '
                'RPIO.GPIO() in windows')
    from unittest.mock import MagicMock
    sys.modules['picamera2'] = MagicMock()
    sys.modules['RPi'] = MagicMock()
    sys.modules['RPi.GPIO'] = MagicMock()
    sys.modules['libcamera'] = MagicMock()

import warnings
import io
import time
from configparser import ConfigParser
from datetime import datetime

import httplib2
import picamera2  # type: ignore[import]
import RPi.GPIO as GPIO  # type: ignore[import]
from libcamera import controls  # type: ignore[import]
from libcamera import Transform  # type: ignore[import]
from oauth2client.service_account import ServiceAccountCredentials
from PIL import Image

# Suppress known warnings with python3.9 and Google auth, TODO: review if python changes
with warnings.catch_warnings():
    warnings.simplefilter(action='ignore', category=FutureWarning)
    from pydrive.drive import GoogleDrive
    from pydrive.auth import GoogleAuth

from atproto import Client, models
from atproto_client.exceptions import BadRequestError, NetworkError, UnauthorizedError
from atproto_client.models.com.atproto.lexicon.schema import CreateRecordResponse
from atproto_client.models.common import XrpcError

import catmonic.catmonic as catmonic  # import folder.file as myModule
from catmon_test_mode_manager import CatmonTestModeManager

###############################################################################
# Define global constants

CONFIG_FILE = 'catmon.ini'  # name of the catmon ini file containing the config data
GPIO.setmode(GPIO.BCM)  # choose BCM convention (rather than BOARD)
REED_SWITCH_INPUT_PIN = 23  # selected gpio pin for reed switch input
REED_SWITCH_BOUNCE_TIME = 400  # ignore switch activation for this many ms
EVENT_GAP = 5  # ignore subsequent events for this many seconds after initial event
TWEET_BOILER_PLATE_TEXT = 'Auto-tweet from catmon:'  # common text for all tweets

# picamera2 settings
# ref: https://datasheets.raspberrypi.com/camera/picamera2-manual.pdf
# - build-date: 2023-04-06, build-version: 196adb6-clean
CAM_RESOLUTION = (640, 480)  # default resolution of 2592 x 1944 is not required
CAM_HORIZONTAL_FLIP = True  # horizontal flip
CAM_DELAY = 0.99  # camera delay tuning param, wait this many seconds before taking pic
CAM_QUALITY = 95  # 95 is max JPG quality
CAM_AE_ENABLE = True  # enable auto-exposure 
CAM_AW_ENABLE = True  # enable auto-white-balance
CAM_AE_EXP_MODE = controls.AeExposureModeEnum.Short  # short exposure to avoid blur
# # set camera alternative values, if required (used during tuning)
# CAM_BRIGHTNESS = 0.3  # -1.0 to 1.0, normal is 0.0
# CAM_CONTRAST: 2.0  # 0.0 to 32.0, normal is 1.0
# CAM_EXP_TIME: 28000  # AeExposureMode Normal is 66638, Short is 33302
# CAM_EXP_VALUE: 1.8  # -8.0 to 8.0, +ve values increase the target brightness
# selects a suitable noise camera reduction mode
# CAM_NOISE_RED_MODE = controls.draft.NoiseReductionModeEnum.HighQuality

###############################################################################
# Set-up catmon config parser


def setup_config_parser():
    """Set-up catmon config parser object."""
    # instantiate config parser and parse the config file
    config = ConfigParser()
    if not config.read(CONFIG_FILE):
        logger.error(f"unexpected error: could not parse config file '{CONFIG_FILE}'")
        raise ValueError(f"unexpected error: could not parse config file "
                         f"'{CONFIG_FILE}'")

    return config


logger.info('parse config file...')
cfg = setup_config_parser()

###############################################################################
# Set catmon capability, defined in the config file

# GDRIVE_ON = True  # True if update to Google drive is on; default is True
# TWEET_ON = True  # True if tweeting is on; default is True
# CLASSIFY_ON = True  # True if classification of catmon images is on; default is True

logger.info('set catmon behaviour, from config file...')
GDRIVE_ON = cfg.getboolean("runtime", "gdrive_on", fallback=True)
TWEET_ON = cfg.getboolean("runtime", "tweet_on", fallback=True)
CLASSIFY_ON = cfg.getboolean("classify_on", "gdrive_on", fallback=True)
logger.info(f'behaviour set: {GDRIVE_ON=},  {TWEET_ON=}, {CLASSIFY_ON=}')

###############################################################################
# Set catmon test mode, defined in the config file and start the test manager

logger.info('set catmon test mode, from config file...')
if PI_HARDWARE:
    test_choice = {
        'mode_no_gpio': cfg.getboolean("runtime",
                                       "mode_no_gpio",
                                       fallback=False),
        'mode_sim_cam_image': cfg.getboolean("runtime",
                                             "mode_sim_cam_image",
                                             fallback=False),
    }
else:
    # no rpi hardware available, so test mode is set automatically
    logger.info('no rpi hardware, test mode set automatically: mode_no_gpio=True, '
                'mode_sim_cam_image=False')
    test_choice = {
        'mode_no_gpio': True,
        'mode_sim_cam_image': True,
    }

# instantiate catmon test mode manager object with test modes
logger.info('initialise CatmonTestModeManager()...')
catmon_tester = CatmonTestModeManager(**test_choice)


###############################################################################
# Define Class

class Catmon:
    def __init__(self):

        logger.info('started catmon at {} ========================'
                    .format(datetime.now()))
         
        # set-up GPIO pin as input
        logger.info('setting up GPIO for reed switch...')
        self.setup_reed_switch()
        logger.info('reed switch set-up, switch input pin {} is {}'
                    .format(REED_SWITCH_INPUT_PIN,
                            self.switch_status(REED_SWITCH_INPUT_PIN)))
        
        # set-up camera
        logger.info('setting up camera...')
        self.camera = self.setup_camera()

        # # set-up catmon config parser
        # logger.info('parse config file...')
        # self.cfg = self.setup_config_parser()
        
        # set-up catmon image classifier
        if CLASSIFY_ON:
            logger.info('classify is on, setting up...')
            self.catmonic_clf = self.setup_classifier()
        else:
            logger.info('classify is off')
        
        # set-up access to Google drive api, credentials and folders
        if GDRIVE_ON:
            logger.info('google drive update is on, setting up...')
            (self.gauth,
             self.gcredentials,
             self.gdrive_folders_dict) = self.setup_gdrive()
        else:
            logger.info('google drive update is off')

        if TWEET_ON:
            logger.info('bluesky update is on, setting up...')
            self.bsky_client, self.bsky_account_name = self.setup_bluesky()
        else:
            logger.info('bluesky update is off')
            
        # start reed switch event loop and handle GPIO pin events
        try:
            logger.info('start reed switch event loop...')
            self.reed_switch_event_loop()
        except KeyboardInterrupt:  # trap a CTRL+C keyboard interrupt
            logger.info('keyboard interrupt at {}'.format(datetime.now()))
            raise
        except Exception as e:
            logger.exception(f'unexpected error {e}')
            raise
        finally:
            logger.info('GPIO cleanup, camera stop and exit...')
            GPIO.cleanup()
            self.camera.stop()

    @staticmethod
    def setup_reed_switch():
        """Set-up reed switch GPIO pin input."""
        # note: using 100K ohm pull down resistor and
        # 1K ohm protection resistor on breadboard
        GPIO.setup(REED_SWITCH_INPUT_PIN, GPIO.IN)

    @staticmethod
    def setup_camera():
        """Set-up camera object."""

        # instantiate the camera object
        camera = picamera2.Picamera2()

        # set the base config for still image
        config = camera.create_still_configuration(
            main={"size": CAM_RESOLUTION},
            # horizontal flip image to match previous camera
            transform=Transform(hflip=CAM_HORIZONTAL_FLIP)
            )
        camera.configure(config)

        # set the image quality and additional controls
        camera.options["quality"] = CAM_QUALITY
        camera.set_controls({
            "AeEnable": CAM_AE_ENABLE,
            "AeExposureMode": CAM_AE_EXP_MODE,  
            "AwbEnable": CAM_AW_ENABLE
            })

        # start the camera with the defined config
        camera.start()

        # capture meta data
        metadata = camera.capture_metadata()
        logger.debug(f"camera metadata: {metadata}")

        return camera

    # @staticmethod
    # def setup_config_parser():
    #     """Set-up catmon config parser object."""
    #     # instantiate config parser and parse the config file
    #     cfg = ConfigParser()
    #     if not cfg.read(CONFIG_FILE):
    #         logger.error("unexpected error: could not parse config file '{}'"
    #                      .format(CONFIG_FILE))
    #         raise ValueError("unexpected error: could not parse config file '{}'"
    #                          .format(CONFIG_FILE))
    #     return cfg

    @staticmethod
    def setup_classifier():
        """Setup catmon image classifier object."""
        # Instantiate the catmonic classifier object
        catmonic_clf = catmonic.Catmonic()
            
        return catmonic_clf

    @staticmethod
    def setup_gdrive():
        """Set-up access to Google drive api, credentials and folders."""
        # read Google Drive user_id, key_file and scope from config file
        _svc_user_id = cfg.get('gdrive', 'svc_user_id')
        svc_key_file = cfg.get('gdrive', 'svc_key_file')
        svc_scope = cfg.get('gdrive', 'svc_scope')
        
        # read gdrive folders info from config file and add to folders dictionary
        gdrive_folders = ['gdrive_default_folder', 'gdrive_default_folder_id',
                          'gdrive_boo_folder', 'gdrive_boo_folder_id',
                          'gdrive_simba_folder', 'gdrive_simba_folder_id',
                          'gdrive_unknown_folder', 'gdrive_unknown_folder_id',
                          'gdrive_auto_discard_folder', 'gdrive_auto_discard_folder_id']
        gdrive_folders_dict = {
            folder: cfg.get('gdrive', folder) for folder in gdrive_folders}

        # set gdrive credentials and authenticate
        gcredentials = ServiceAccountCredentials.from_json_keyfile_name(
            svc_key_file,
            scopes=svc_scope)
        gcredentials.authorize(httplib2.Http())
        gauth = GoogleAuth()
        gauth.credentials = gcredentials

        return gauth, gcredentials, gdrive_folders_dict

    def setup_bluesky(self):
        """Set-up access to Bluesky client and login."""
        client = Client()
        account_name = cfg.get("bluesky", "account_name")
        self.bsky_login(client)
        return client, account_name
            
    def reed_switch_event_loop(self):
        """Wait for reed switch event and handle."""
        prev_event_time = None
        while True:
            try:                
                # check test mode 
                if catmon_tester.mode_no_gpio:
                    # testing without GPIO, simulate single call to the reed switch
                    # event handler
                    logger.info(
                        "override catmon behaviour and break: "
                        f"{catmon_tester.mode_no_gpio=}")
                    self.reed_switch_event_handler(REED_SWITCH_INPUT_PIN)
                    break
                    
                logger.info('waiting for reed switch (pin {}) to activate event '
                            'handler...'
                            .format(REED_SWITCH_INPUT_PIN))
                GPIO.wait_for_edge(REED_SWITCH_INPUT_PIN,
                                   GPIO.RISING,
                                   REED_SWITCH_BOUNCE_TIME)

                # switch activated, check that reed switch pin is high
                # this is required to filter out 'short-lived' electrical
                # interference switch events
                event_time = datetime.now()
                logger.debug('switch activated, switch is {}'
                             .format(self.switch_status(REED_SWITCH_INPUT_PIN)))
                logger.debug('previous event time is {}'.format(prev_event_time))
                if GPIO.input(REED_SWITCH_INPUT_PIN) == GPIO.LOW:
                    # switch should be high, so ignore event
                    logger.info('false alarm at {}: switch is low, so ignore event'
                                .format(event_time))
                    continue

                # check event time and call reed switch event handler
                # ignore the event if it is within the defined 'event gap'
                if prev_event_time is None:  # first call
                    self.reed_switch_event_handler(REED_SWITCH_INPUT_PIN)
                    prev_event_time = event_time
                else:
                    secs_since_previous_event = self.secs_diff(
                        event_time, prev_event_time)
                    if secs_since_previous_event < EVENT_GAP:  # ignore event
                        logger.info('ignore event at {}, within {}s of previous event'
                                    .format(event_time, EVENT_GAP))
                    else:
                        self.reed_switch_event_handler(REED_SWITCH_INPUT_PIN)
                        prev_event_time = event_time
            except Exception as e:
                logger.error(f"unexpected error {e}")
                raise

    def reed_switch_event_handler(self, switch_pin):
        """Handle events when reed switch on switch_pin is activated."""
        
        # set-up child logger so events can be clearly seen in the log
        logger_eh = logger.getChild('event')

        # log event handler start and event time
        logger_eh.info('started, switch on pin {} is {} -------'
                       .format(switch_pin,
                               self.switch_status(switch_pin)))
        event_time = datetime.now()
        logger_eh.info('new event at {}'.format(event_time))
        
        # generate image filename
        image_file_prefix = catmon_tester.test_file_prefix \
            if catmon_tester.is_testing else ''
        image_file = (
            f"{image_file_prefix}{datetime.now().strftime('%Y-%m-%d_%H%M%S')}.jpg")
        logger_eh.debug((
            f"generated image filename {image_file=}, "
            f"{image_file_prefix=}, {catmon_tester.is_testing=}"))
        
        # capture image using pi cam and save to file
        if not catmon_tester.mode_sim_cam_image:
            logger_eh.info('capturing image and save to file...')
            if CAM_DELAY > 0:  # add the delay, if set
                time.sleep(CAM_DELAY)
            im_metadata = self.camera.capture_file(image_file)
            logger_eh.info(f"pic taken {image_file}")
            logger_eh.info(
                f"estimated image brightness (Lux) is {im_metadata['Lux']:.2f}, "
                f"image ExposureTime is {im_metadata['ExposureTime']}ms")
            logger_eh.debug(f"image metadata: {im_metadata}")
         
#         # temporarily capture image as np array, to see if quality improves
#         np_array = self.camera.capture_array("main")
#         logger_eh.info(f"np_array shape: {np_array.shape}")
#         from PIL import Image as im
#         im.fromarray(np_array).save(
#             f"array_{image_file}", quality=95, subsampling=0)
        
        # if mode_sim_cam_image override image file, use simulated test image of cat
        if catmon_tester.mode_sim_cam_image:
            logger_eh.info(
                f"override catmon behaviour: {catmon_tester.mode_sim_cam_image=}")
            # set default pattern: matches 3 unseen images: boo, simba and unknown
            pattern = None
            # # this pattern matches 2 unseen images: boo and simba
            # pattern = './images/2023*.jpg'
            image_file = catmon_tester.get_test_image(image_pattern=pattern)
            if image_file:
                logger_eh.info(f'simulated cat image: {image_file=}')
            else:
                raise ValueError('unexpected error, no image file found for pattern')
        
        # classify image
        if CLASSIFY_ON:
            logger_eh.info('classify image using classifier...')
            # open the PIL image using the given image path
            pil_image = self.open_image(image_file)

            # classify the image using catmonic
            # assign the classification label, probability and model_name
            cfn_label, cfn_probability, cfn_model_name = (
                self.catmonic_clf.predict_catmon_image(pil_image))
            logger_eh.info(
                f"classification: {cfn_label}, {cfn_probability:.2%} "
                f"({cfn_model_name})")
        else:
            cfn_label, cfn_probability, cfn_model_name = (None, None, None)

        # upload image to gdrive
        if GDRIVE_ON:
            logger_eh.info('upload image to gdrive using api...')
            if self.gcredentials.access_token_expired:
                logger_eh.info('gdrive access token expired, refreshing...')
                self.gcredentials.refresh(httplib2.Http())

            gdrive_api = GoogleDrive(self.gauth)
            
            # set target folder info
            if CLASSIFY_ON:
                # set folder for classification data
                (gdrive_target_folder,
                 gdrive_target_folder_id) = self.get_gdrive_folder_for_cfn(cfn_label)
            else:
                # use default foldere
                gdrive_target_folder = self.gdrive_folders_dict['gdrive_default_folder']
                gdrive_target_folder_id = (
                    self.gdrive_folders_dict['gdrive_default_folder_id']
                )

            logger_eh.info('uploading image {} to gdrive folder {}...'
                           .format(image_file, gdrive_target_folder))
            this_file = gdrive_api.CreateFile(
                {'parents': [{'kind': 'drive#fileLink',
                              'id': gdrive_target_folder_id}]})
            # read file and set it as the content of this instance
            this_file.SetContentFile(image_file)
            this_file.Upload()

        # tweet image with text
        if TWEET_ON:
            logger_eh.info('tweet image with text using api')
            alt_text = None
            # create tweet text
            if CLASSIFY_ON:
                # create tweet_text using classification data
                tweet_text = self.get_tweet_text_for_cfn(
                    cfn_label=cfn_label,
                    cfn_model_name=cfn_model_name,
                    cfn_probability=cfn_probability,
                    image_file=image_file,
                    event_time=event_time)
                alt_text = cfn_label
                logger_eh.debug(f"tweet text with classification:\n{tweet_text}")
            else:
                # no classification, so keep tweet text simple
                tweet_text = f"{TWEET_BOILER_PLATE_TEXT} {image_file}"
                logger_eh.debug(f"tweet text, no classification:\n{tweet_text}")

            logger_eh.info('{} tweeting {} (with image)...'
                           .format(self.bsky_account_name,
                                   tweet_text.replace('\n', ' ')))

            # send tweet with media using the Bluesky client
            self.bsky_send_post_with_pil_image(
                self.bsky_client,
                self.open_image(image_file),
                post_text=tweet_text,
                image_alt_text=alt_text,
            )

        logger_eh.info('complete, switch on pin {} is {} -------'
                       .format(switch_pin,
                               self.switch_status(switch_pin)))
        
    def get_gdrive_folder_for_cfn(self, cfn_label):
        """Return gdrive target folder name and id for given classification label."""
        
        # determine folders
        if cfn_label == 'boo':
            gdrive_target_folder = self.gdrive_folders_dict['gdrive_boo_folder']
            gdrive_target_folder_id = self.gdrive_folders_dict['gdrive_boo_folder_id']
        elif cfn_label == 'simba':
            gdrive_target_folder = self.gdrive_folders_dict['gdrive_simba_folder']
            gdrive_target_folder_id = self.gdrive_folders_dict['gdrive_simba_folder_id']
        elif cfn_label == 'unknown':
            # TO DO: if dark image then send to auto_discard folder
            gdrive_target_folder = self.gdrive_folders_dict['gdrive_unknown_folder']
            gdrive_target_folder_id = (
                self.gdrive_folders_dict['gdrive_unknown_folder_id']
            )
        else:
            raise ValueError(f'cfn_label {cfn_label} not recognised')
            
        return gdrive_target_folder, gdrive_target_folder_id

    def bsky_send_post_with_pil_image(
            self,
            client: Client,
            pil_image: Image.Image,
            post_text: str,
            image_alt_text: str,
            image_format: str = "JPEG",
            retries: int = 3,
            retry_delay: float = 5.0,
    ) -> CreateRecordResponse:
        """Post a PIL Image to Bluesky.

        Handles expired/invalid tokens by re-authenticating.
        Handles transient network errors by retrying up to `retries` times.

        Args:
            client: Authenticated Bluesky client instance.
            pil_image: PIL Image to post.
            post_text: Text content of the post.
            image_alt_text: Alt text for the image.
            image_format: PIL image format to serialise as. Defaults to "JPEG".
                Note: pil_image.save() will raise if the format is unsupported
                or the image is invalid; this is allowed to propagate to the caller.
            retries: Number of attempts for network errors. Must be at least 1.
                Defaults to 3.
            retry_delay: Seconds between network error retries. A fixed delay is
                used rather than exponential backoff, which is sufficient for this
                use case. Defaults to 5.0.

        Returns:
            CreateRecordResponse containing the URI and CID of the created post.

        Raises:
            UnauthorizedError: If re-authentication fails or credentials are invalid.
            BadRequestError: If the request fails for a reason other than an expired
            token.
            NetworkError: If the network fails after all retries are exhausted.
            ValueError: If retries is less than 1.
        """
        # prepare image
        buf = io.BytesIO()
        pil_image.save(buf, format=image_format)
        img_bytes = buf.getvalue()

        aspect_ratio = models.AppBskyEmbedDefs.AspectRatio(
            width=pil_image.width,
            height=pil_image.height,
        )

        def _send() -> CreateRecordResponse:
            return client.send_image(
                text=post_text,
                image=img_bytes,
                image_alt=image_alt_text,
                image_aspect_ratio=aspect_ratio,
            )

        # send image and handle errors; bsky_login again if token is invalid or expired
        for attempt in range(retries):
            try:
                return _send()
            except UnauthorizedError:
                logger.info(
                    "Received UnauthorizedError, so reset token with bsky_login and "
                    "retry send"
                )
                self.bsky_login(client)
                return _send()
            except BadRequestError as e:
                if (
                        e.response is not None
                        and isinstance(e.response.content, XrpcError)
                        and e.response.content.error in ("InvalidToken", "ExpiredToken")
                ):
                    logger.info(
                        "Received BadRequestError for invalid or expired token, so "
                        "reset token with bsky_login and retry send"
                    )
                    self.bsky_login(client)
                    return _send()
                else:
                    logger.error('Unexpected BadRequestError, raise')

                    raise
            except NetworkError:
                if attempt < retries - 1:
                    logger.info('Received NetworkError: retry')
                    time.sleep(retry_delay)
                else:
                    logger.error('Received NetworkError: retries complete, raise')
                    raise

        raise ValueError(f'retries must be at least 1, got {retries}')

    @staticmethod
    def bsky_login(client):
        """Return logged in Bluesky client."""
        # read the key Bluesky info from the config file and log client in
        bsky_login_name = cfg.get('bluesky', 'login_name')
        bsky_password = cfg.get('bluesky', 'password')
        return client.login(bsky_login_name, bsky_password)

    @staticmethod
    def get_tweet_text_for_cfn(cfn_label,
                               cfn_model_name,
                               cfn_probability,
                               image_file,
                               event_time):
        """Return specific tweet text for given classification data."""
        # determine greeting
        if event_time.hour < 12:
            greeting = 'Good morning'
        elif 12 <= event_time.hour < 18:
            greeting = 'Good afternoon'
        else:
            greeting = 'Good evening'
            
        if event_time.day == 25 and event_time.month == 12:
            greeting = greeting + " and Happy Christmas"
        
        # determine text
        if cfn_label == 'boo':
            text = (
                f"{greeting} Boo, aka Fluff Bag!\n\n"
                f"Catmonic (using {cfn_model_name}) says the likelihood of Boo is "
                f"{cfn_probability:.1%}\n\n"
                f"{TWEET_BOILER_PLATE_TEXT} {image_file}"
                )
        elif cfn_label == 'simba':
            text = (
                f"{greeting} Simba, aka Mr Handsome!\n\n"
                f"Catmonic (using {cfn_model_name}) says the likelihood of Simba is "
                f"{cfn_probability:.1%}\n\n"
                f"{TWEET_BOILER_PLATE_TEXT} {image_file}"
                )
        elif cfn_label == 'unknown':
            text = (
                f"{greeting} cat of mystery!\n\n"
                f"Catmonic (using {cfn_model_name}) says the likelihood is "
                f"{cfn_probability:.1%}\n\n"
                f"{TWEET_BOILER_PLATE_TEXT} {image_file}"
                )
        else:
            raise ValueError(f'cfn_label {cfn_label} not recognised')
            
        return text

    @staticmethod
    def open_image(image_path):
        """Return PIL image for given image file path."""
        try:
            image = Image.open(image_path)
            return image
        except IOError as e:
            logger.error(f"Error opening image: {e}")
            return None

    @staticmethod
    def secs_diff(newer_datetime, older_datetime):
        """Return difference in seconds between given datetimes."""
        return (newer_datetime - older_datetime).total_seconds()

    @staticmethod
    def switch_status(pin):
        """Return high if GPIO is high else return low."""
        return 'high' if GPIO.input(pin) == GPIO.HIGH else 'low'


###############################################################################
# Define main function


def main():
    """Main program."""
    
    # instantiate catmon object
    # starts reed switch event loop and handles events
    Catmon()


if __name__ == "__main__":
    main()
    
