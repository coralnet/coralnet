# Privacy Policy

We at CoralNet highly encourage public sharing of research data for the greater good. However, we realize that data privacy is preferred in some cases, especially for newer projects. So, sources have two visibility options, **public** or **private**.

Note that you may switch your source between the two options at any time, and we encourage switching your private sources to public whenever you are comfortable doing so.


## Public sources

- All of your source's images and annotation data are available for the public to browse and download (including original images in full resolution).

- Only members of the source can add or edit content. Members include the source creator, and anyone invited into the source by a member.


## Private sources

- All users can still see your source on the world map, based on the source's latitude and longitude settings. Here, they can also see the name, description, affiliation, and total number of images in your source - but no example images.

- Label information pages - public to all users - list the names of all sources that use the label, including private sources. Also, these label pages show example image 'patches' (small thumbnail cut-outs of a larger image) of point annotations using that label. These patches can come from any source using the label, but if a particular patch is from a private source, the name of the patch's source will not be given.

- Only members of the source (invited with View, Edit, or Admin permissions) can browse all of the source's data, including full images and their annotations. Other users will be unable to browse pages and images within the source, even if they know the URLs.

- Each CoralNet classifier is only trained on data belonging to the classifier's source. However, CoralNet's site-wide feature extractors have been trained on both public and private sources up to 2021.

- CoralNet's site administrators can see private sources' content. This is often necessary for troubleshooting purposes.


## User account privacy

- Your username (handle) is public on CoralNet through the list of profiles.

- You may choose to make your user profile (including first name, last name, and affiliation) public for everyone, public for registered users only, or private.

- The email address associated with your account is not publicly viewable. However, CoralNet's administrators are able to see users' email addresses; this is sometimes necessary for troubleshooting email delivery.

- CoralNet's administrators will never ask you for your password. If you get an email asking you for your password, it didn't come from us.

- You may request to have your user account deleted by using the [contact form](TODO); select the "User account question" category and make sure you are logged in as the account you want to delete. Before you request this, please ensure that you no longer have any sources where you are the only Admin member. If you'd like to transfer ownership of a source to the CoralNet admins, we're happy to arrange that.


## Other privacy information

- When you upload images, CoralNet doesn't strip their EXIF metadata. If you don't want the EXIF metadata on CoralNet, you're responsible for stripping that metadata before you upload. 

- The CoralNet website uses cookies for login, and third-party cookies for Google Analytics.

- CoralNet's servers and data are hosted by Amazon in the United States.


## Disclaimer

We CoralNet administrators implement, follow, update, and communicate our privacy policy with a best effort. We do this with the motivations of treating research communities with respect and providing a service that people will want to use. However, we cannot make formal guarantees about keeping private data private, or about keeping this policy 100% complete and up to date at all times. Your usage of this website is at your own risk.


-----


# Terms of Service


## Content rights / permission / licensing

Don't upload other people's content (images, annotations, etc.) unless you have the permission or rights to do so.

When you make your source public, we do not assign a default license regarding what visitors are allowed to do with the source's content. If you want to clarify how visitors may reshare or otherwise use that content, you may include (or link to) such information in the source's description.

Technically, CoralNet requires a content license from you to carry out core site functionality: to store your images on its servers, crop the images, resize the images, display the cropped/resized versions on various pages, extract features for classifier training, and so on. So, by uploading your content to CoralNet, you agree to allow CoralNet to do these things. Also, you agree that this license is transferable, in the potential event that CoralNet cannot continue in its current form and decides to transfer CoralNet-hosted content to a successor. (However, you are also free to delete your data in that event if you wish).


## CoralNet's feature extractor weights

CoralNet's EfficientNet feature extractor weights, deployed for CoralNet's use in 2021, are available on request for free, on the following conditions:

1. You may only use the weights for non-commercial purposes.
2. You may not redistribute the weights.
3. When publishing your work, please credit [our paper](https://openaccess.thecvf.com/content/ICCV2021W/OceanVision/papers/Chen_A_New_Deep_Learning_Engine_for_CoralNet_ICCVW_2021_paper.pdf):

   Q. Chen, O. Beijbom, S. Chan, J. Bouwmeester, D. Kriegman. "A New Deep Learning Engine for CoralNet". International Conference on Computer Vision (ICCV) Workshops, 2021. 

To request the weights, you may use our [contact form](TODO), selecting the category "Extractor weights request". Please provide a description of your project when you submit your request.


## Disclaimer

CoralNet strives to produce image classifiers whose outputs - including annotations and confidence scores - are accurate and helpful. However, we cannot provide guarantees about this. You're responsible for the amount of trust you put in our image classification system.


-----


# Changes to Privacy & Terms

Changes from December 2026 onward can be found [here](https://github.com/coralnet/coralnet/commits/main/project/lib/templates/lib/privacy_and_terms.md).

Prior to December 2026, the privacy & terms page was instead just the privacy policy page. Changes to that incarnation of the page can be found [here](https://github.com/coralnet/coralnet/commits/main/project/lib/templates/lib/privacy_policy.md).

Prior to July 2025, the privacy policy was instead known as the "data policy" and was just one section of the About page. Therefore, there isn't a particularly clean change-log view for the data policy from this period. However, to view changes to the About page as a whole prior to July 2025, go [here](https://github.com/coralnet/coralnet/commits/1.22/project/lib/templates/lib/about.html); each change may or may not include changes to the data policy section.

Changes take effect on the date of the subsequent [production update](https://github.com/coralnet/coralnet/blob/main/CHANGELOG.md). Changes from July 2025 onward will be announced on the Google Group and/or CoralNet's blog.
