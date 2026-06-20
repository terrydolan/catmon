# Catmon

*Catmon* is a cat flap monitor application written in python.
It takes a picture when a cat enters through a cat flap, uploads the picture 
to a private Google drive and tweets it on social media.

*Catmon* monitors two house cats called Boo and Simba.
The application was written in 2015 and has been continuously running on a
Raspberry Pi since then, tweeting over 37,000 times at the last count!

*Catmon* was subject to a major update in October 2023 to include the catmon 
image classifier (aka *Catmonic*) and a port to a 64-bit raspberry pi 3b+ 
running Bullseye, giving *Catmon* the ability to identify Boo or Simba.
The original *Catmonic* was a pytorch deep learning module using MobileNetv2 
that classifies a catmon image with the cat's name and a probability.

*Catmon* was updated in February 2025 to change *Catmonic* to use a 
cloud-based Landing Lens model. 
Like the original MobileNet model, the Landing Lens model was also trained with 
images of Boo and Simba.
*Catmonic* correctly classifies most of the images. 

*Catmon* was updated in June 2026 to change the tweet target to
[@boosimba on Bluesky](https://bsky.app/profile/boosimba.bsky.social) from
[@boosimba on Twitter](https://twitter.com/boosimba).

# Set Up

![](https://blogger.googleusercontent.com/img/b/R29vZ2xl/AVvXsEhySOExSCqLlD-fYwAcoWfs6vEZRYDJK4_-YhsYZF0Ye5JEZBQT34OFghGuLf-0503_laro2IrSfkgIXH863QvkBB7ZI2YJK8Uy4WTm2t3N09xPPS-js6HZIJTA6jdykjL1t9PYdkodwN5AGvToMZeAxV6Yoxu3Ar8boMAZveWHEZvpw7JAEtp6N6G0j4w/s1500/catmon%20solution%20overview.jpg "Catmon Solution Overview")

See [Terry's original blog about *Catmon*](https://terrysmusings.blogspot.com/2015/03/catmon.html) 
for information on how to set up the hardware and software, and some of the 
learning along the way.
It also includes a summary of the major enhancements.

# Run Catmon
Clone the project from GitHub, cd to project-catmon and simply run:
```
python catmon.py
```

*Catmon* will continue to run until you tell it to stop using CTRL-C. 
By default, it logs to *catmon.log* and *stdout*.

# Component List

*Catmon* uses the following software and hardware components:

- software: python3, RPi.GPIO, picamera2, catmonic-landing-lens package, 
  atproto, pydrive, pillow, oath2client, httplib2, ...
- hardware: raspberry pi, wi-fi adapter, cobbler, breadboard and electronic
  components, reed switch, small magnet, camera module, camera mount, camera 
  tripod, ...

## Related Catmon Projects

1. *Catmonic-landinglens*: a pytorch deep learning package that classifies a 
   cat image with the cat's name and a probability. 
   It uses a pre-built LandingLens ConvNext-\[29M\] model trained with the 
   catmon dataset and deployed on the LandingLens cloud.  
   [catmonic-landinglens repo](https://github.com/terrydolan/catmonic-landinglens)
2. *Catmonic-mobilenet*: the original pytorch deep learning module that 
   classifies a cat image with the cat's name and a probability.
   The model used 'transfer learning' with a pre-trained MobileNetv2 model 
   applied to the catmon dataset. 
   This model ran on the pi.  
   [catmonic-mobilenet repo](https://github.com/terrydolan/catmonic-mobilenet)
3. *Catmon Image Tagger*: a web app that provides a UI to help tag a set of 
   catmon images as either 'Boo' or 'Simba' or 'Unknown'.
   The results are saved to a private Google drive.  
   [catmon-img-tag repo](https://github.com/terrydolan/catmon-img-tag)
4. *Catmon Last Seen*: an application that shows when Boo or Simba were
   last seen, using the output from *Catmon* and the *Catmon Image
   Classifier*.  
   [catmon-lastseen repo](https://github.com/terrydolan/catmon-lastseen)

Terry Dolan  
June 2026